from dataclasses import dataclass


@dataclass(frozen=True)
class RegionMatch:
    id: int
    code: str
    name: str


@dataclass(frozen=True)
class DepartmentMatch:
    id: int
    code: str
    name: str


@dataclass(frozen=True)
class CommuneMatch:
    id: int
    insee_code: str
    name: str


@dataclass(frozen=True)
class IrisMatch:
    id: int
    code: str
    name: str | None


@dataclass(frozen=True)
class ResolvedGeography:
    region: RegionMatch | None
    department: DepartmentMatch | None
    commune: CommuneMatch | None
    iris: IrisMatch | None