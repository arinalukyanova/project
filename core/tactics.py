from __future__ import annotations

from dataclasses import dataclass, field
from core.models import BattleMap, Building, GameObject, Position, TerrainTile, Unit


@dataclass
class ThreatAssessment:
    target: GameObject
    distance: int
    estimated_damage: int
    can_eliminate: bool
    threat_score: int

    def format_line(self) -> str:
        kill_mark = " [ДОБИВАНИЕ]" if self.can_eliminate else ""
        return (
            f"Цель '{self.target.name}' ({self.target.owner}): "
            f"дист={self.distance}, урон≈{self.estimated_damage}, "
            f"HP={self.target.stats.hp}/{self.target.stats.max_hp}, счёт={self.threat_score}{kill_mark}"
        )


@dataclass
class FormationReport:
    owner: str
    total_units: int
    alive_units: int
    total_hp: int
    total_attack: int
    total_defense: int
    total_kills: int

    def summary_text(self) -> str:
        return (
            f"Строй [{self.owner}]: живых={self.alive_units}/{self.total_units}, "
            f"суммарный HP={self.total_hp}, ATK={self.total_attack}, "
            f"DEF={self.total_defense}, убийств={self.total_kills}"
        )


@dataclass
class TacticalAdvisor:
    """Анализирует поле боя, оценивает угрозы и подбирает оптимальные позиции и цели."""

    battle_map: BattleMap
    default_danger_weight: int = 2

    def estimate_damage(self, attacker: Unit, defender: GameObject) -> int:
        if not attacker.stats.is_alive() or not defender.stats.is_alive():
            return 0
        tile = self.battle_map.get_tile(defender.position)
        tile_def = tile.defense_bonus if tile is not None else 0
        eff_def = max(0, defender.stats.defense + tile_def - attacker.stats.armor_pierce)
        return max(1, attacker.stats.attack - eff_def)

    def assess_targets(self, actor: Unit, candidates: list[GameObject]) -> list[ThreatAssessment]:
        assessments: list[ThreatAssessment] = []
        for obj in candidates:
            if not obj.stats.is_alive() or obj.owner == actor.owner:
                continue
            dist = actor.position.distance_to(obj.position)
            dmg = self.estimate_damage(actor, obj)
            can_kill = dmg >= obj.stats.hp
            in_range_bonus = 25 if dist <= actor.attack_range else 0
            kill_bonus = 60 if can_kill else 0
            proximity_score = max(0, 40 - dist * 5)
            score = dmg * self.default_danger_weight + in_range_bonus + kill_bonus + proximity_score
            assessments.append(
                ThreatAssessment(
                    target=obj,
                    distance=dist,
                    estimated_damage=dmg,
                    can_eliminate=can_kill,
                    threat_score=score,
                )
            )
        assessments.sort(key=lambda item: item.threat_score, reverse=True)
        return assessments

    def best_target(self, actor: Unit, candidates: list[GameObject]) -> GameObject | None:
        ranked = self.assess_targets(actor, candidates)
        if not ranked:
            return None
        return ranked[0].target

    def reachable_neighbors(self, pos: Position) -> list[TerrainTile]:
        result: list[TerrainTile] = []
        for nb in pos.neighbors():
            if not self.battle_map.in_bounds(nb):
                continue
            tile = self.battle_map.get_tile(nb)
            if tile is not None and tile.is_walkable():
                result.append(tile)
        return result

    def safest_neighbor(self, pos: Position, enemies: list[GameObject]) -> Position:
        options = self.reachable_neighbors(pos)
        if not options:
            return pos
        alive_enemies = [e for e in enemies if e.stats.is_alive()]
        if not alive_enemies:
            best_tile = max(options, key=lambda t: t.defense_bonus)
            return Position(best_tile.x, best_tile.y)

        def cell_risk(tile: TerrainTile) -> tuple[int, int]:
            cell_pos = Position(tile.x, tile.y)
            threat = sum(max(1, 30 - e.position.distance_to(cell_pos) * 5) for e in alive_enemies)
            return (threat - tile.defense_bonus * 2, tile.move_cost)

        chosen = min(options, key=cell_risk)
        return Position(chosen.x, chosen.y)

    def build_formation_report(self, owner: str, objects: list[GameObject]) -> FormationReport:
        owned_units = [o for o in objects if o.owner == owner and isinstance(o, Unit)]
        alive = [u for u in owned_units if u.stats.is_alive()]
        return FormationReport(
            owner=owner,
            total_units=len(owned_units),
            alive_units=len(alive),
            total_hp=sum(u.stats.hp for u in alive),
            total_attack=sum(u.stats.attack for u in alive),
            total_defense=sum(u.stats.defense for u in alive),
            total_kills=sum(u.kills for u in owned_units),
        )

    def count_enemy_buildings(self, owner: str, objects: list[GameObject]) -> int:
        return sum(
            1
            for o in objects
            if o.owner != owner and isinstance(o, Building) and o.stats.is_alive()
        )