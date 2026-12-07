from typing import override


class Base:
    def metrics(self) -> list[str]:
        return []

    def measures(self) -> list[str]:
        return []


class Child(Base):
    @override
    def metrics(self) -> list[str]:
        return []

    def measures(self) -> list[str]:
        return []
