from __future__ import annotations

from abc import ABC, abstractmethod


class SecretVault(ABC):
    """Proxy — контроль доступа."""

    @abstractmethod
    def read_plans(self) -> str:
        raise NotImplementedError


class RealVault(SecretVault):
    def read_plans(self) -> str:
        return "Секретный план осады"


class VaultProxy(SecretVault):
    def __init__(self, has_access: bool) -> None:
        self._real = RealVault()
        self._has_access = has_access

    def read_plans(self) -> str:
        if not self._has_access:
            return "Доступ запрещён"
        return self._real.read_plans()


class LegacyLogger:
    """Adapter — сторонний интерфейс."""

    def write_line(self, text: str) -> None:
        print(f"[LEGACY] {text}")


class GameLogger(ABC):
    @abstractmethod
    def log(self, message: str) -> None:
        raise NotImplementedError


class LegacyLoggerAdapter(GameLogger):
    def __init__(self, legacy: LegacyLogger) -> None:
        self._legacy = legacy

    def log(self, message: str) -> None:
        self._legacy.write_line(message)


class RenderDevice(ABC):
    """Bridge — реализация вывода."""

    @abstractmethod
    def show(self, content: str) -> str:
        raise NotImplementedError


class ConsoleDevice(RenderDevice):
    def show(self, content: str) -> str:
        return f"Консоль: {content}"


class ReportView(ABC):
    """Bridge — абстракция."""

    def __init__(self, device: RenderDevice) -> None:
        self.device = device

    @abstractmethod
    def render(self, title: str) -> str:
        raise NotImplementedError


class TurnReportView(ReportView):
    def render(self, title: str) -> str:
        return self.device.show(f"Отчёт хода — {title}")