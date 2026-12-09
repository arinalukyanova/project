from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TransactionRecord:
    kind: str
    amount: int
    balance_after: int
    note: str


class TreasuryAccount:
    """Казна / банковский счёт фракции (удобно проверять в тестах и через моки)."""

    def __init__(self, owner: str, initial_balance: int = 200, overdraft_limit: int = 0) -> None:
        if initial_balance < 0:
            raise ValueError("Начальный баланс не может быть отрицательным")
        if overdraft_limit < 0:
            raise ValueError("Лимит овердрафта не может быть отрицательным")
        self.owner = owner
        self._balance = initial_balance
        self.overdraft_limit = overdraft_limit
        self.history: list[TransactionRecord] = []

    @property
    def balance(self) -> int:
        return self._balance

    def deposit(self, amount: int, note: str = "Пополнение") -> int:
        if amount <= 0:
            raise ValueError("Сумма пополнения должна быть больше нуля")
        self._balance += amount
        self.history.append(
            TransactionRecord(kind="deposit", amount=amount, balance_after=self._balance, note=note)
        )
        return self._balance

    def withdraw(self, amount: int, note: str = "Расход") -> bool:
        if amount <= 0:
            raise ValueError("Сумма списания должна быть больше нуля")
        if self._balance - amount < -self.overdraft_limit:
            self.history.append(
                TransactionRecord(kind="declined", amount=amount, balance_after=self._balance, note=f"Отказ: {note}")
            )
            return False
        self._balance -= amount
        self.history.append(
            TransactionRecord(kind="withdraw", amount=amount, balance_after=self._balance, note=note)
        )
        return True

    def transfer_to(self, target: TreasuryAccount, amount: int, note: str = "Перевод") -> bool:
        if not self.withdraw(amount, note=f"Перевод -> {target.owner}: {note}"):
            return False
        target.deposit(amount, note=f"Перевод от {self.owner}: {note}")
        return True

    def total_spent(self) -> int:
        return sum(r.amount for r in self.history if r.kind == "withdraw")

    def total_earned(self) -> int:
        return sum(r.amount for r in self.history if r.kind == "deposit")