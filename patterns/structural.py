from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class SecretVault(ABC):
    """Proxy — управление доступом и аудит обращений к секретным планам."""

    @abstractmethod
    def read_plans(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def write_plan(self, new_plan: str) -> str:
        raise NotImplementedError


class RealVault(SecretVault):
    def __init__(self, initial_plan: str = "Секретный план осады восточных ворот") -> None:
        self._plan = initial_plan
        self._reads = 0
        self._writes = 0

    def read_plans(self) -> str:
        self._reads += 1
        return f"{self._plan} (чтение #{self._reads})"

    def write_plan(self, new_plan: str) -> str:
        self._plan = new_plan
        self._writes += 1
        return f"План обновлён (правка #{self._writes}): {self._plan}"


class VaultProxy(SecretVault):
    def __init__(self, has_access: bool, can_edit: bool = False, role: str = "разведчик") -> None:
        self._real = RealVault()
        self._has_access = has_access
        self._can_edit = can_edit
        self._role = role
        self.audit_log: list[str] = []

    def grant_access(self, can_edit: bool = False) -> None:
        self._has_access = True
        self._can_edit = can_edit
        self.audit_log.append(f"Выдан доступ роли '{self._role}' (редактирование={can_edit})")

    def revoke_access(self) -> None:
        self._has_access = False
        self._can_edit = False
        self.audit_log.append(f"Доступ отозван у роли '{self._role}'")

    def read_plans(self) -> str:
        if not self._has_access:
            entry = f"Отказ в чтении для роли '{self._role}'"
            self.audit_log.append(entry)
            return "Доступ запрещён"
        entry = f"Чтение разрешено для роли '{self._role}'"
        self.audit_log.append(entry)
        return self._real.read_plans()

    def write_plan(self, new_plan: str) -> str:
        if not self._has_access or not self._can_edit:
            entry = f"Отказ в изменении плана для роли '{self._role}'"
            self.audit_log.append(entry)
            return "Недостаточно прав для изменения плана"
        entry = f"Изменение плана ролью '{self._role}'"
        self.audit_log.append(entry)
        return self._real.write_plan(new_plan)


class LegacyLogger:
    """Adapter — сторонний/устаревший класс логирования."""

    def __init__(self) -> None:
        self.history: list[str] = []

    def write_line(self, text: str) -> None:
        formatted = f"[LEGACY] {text}"
        self.history.append(formatted)
        print(formatted)

    def write_tagged(self, tag: str, text: str) -> None:
        formatted = f"[LEGACY:{tag}] {text}"
        self.history.append(formatted)
        print(formatted)

    def clear_history(self) -> None:
        self.history.clear()


class GameLogger(ABC):
    @abstractmethod
    def log(self, message: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def warn(self, message: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def error(self, message: str) -> None:
        raise NotImplementedError


class LegacyLoggerAdapter(GameLogger):
    def __init__(self, legacy: LegacyLogger) -> None:
        self._legacy = legacy

    def log(self, message: str) -> None:
        self._legacy.write_line(message)

    def warn(self, message: str) -> None:
        self._legacy.write_tagged("WARN", message)

    def error(self, message: str) -> None:
        self._legacy.write_tagged("ERROR", message)


class RenderDevice(ABC):
    """Bridge — реализация устройства вывода."""

    @abstractmethod
    def show(self, content: str) -> str:
        raise NotImplementedError


class ConsoleDevice(RenderDevice):
    def show(self, content: str) -> str:
        return f"Консоль: {content}"


class FileBufferDevice(RenderDevice):
    def __init__(self) -> None:
        self.lines: list[str] = []

    def show(self, content: str) -> str:
        self.lines.append(content)
        return f"Буфер [{len(self.lines)}]: {content}"


class MarkdownDevice(RenderDevice):
    def show(self, content: str) -> str:
        return f"- **{content}**"


@dataclass
class MatchSummaryData:
    turn_number: int
    active_faction: str
    alive_units: int
    gold: int

    def format_line(self) -> str:
        return (
            f"Ход {self.turn_number} | Фракция: {self.active_faction} | "
            f"Живых юнитов: {self.alive_units} | Золото: {self.gold}"
        )


class ReportView(ABC):
    """Bridge — абстракция представления отчётов."""

    def __init__(self, device: RenderDevice) -> None:
        self.device = device

    def set_device(self, device: RenderDevice) -> None:
        self.device = device

    @abstractmethod
    def render(self, title: str) -> str:
        raise NotImplementedError


class TurnReportView(ReportView):
    def render(self, title: str) -> str:
        return self.device.show(f"Отчёт хода — {title}")


class EconomyReportView(ReportView):
    def __init__(self, device: RenderDevice, gold: int, income: int) -> None:
        super().__init__(device)
        self.gold = gold
        self.income = income

    def render(self, title: str) -> str:
        return self.device.show(f"{title}: казна {self.gold} золота, доход +{self.income}/ход")


class MatchSummaryReportView(ReportView):
    def __init__(self, device: RenderDevice, summary: MatchSummaryData) -> None:
        super().__init__(device)
        self.summary = summary

    def render(self, title: str) -> str:
        return self.device.show(f"{title} -> {self.summary.format_line()}")