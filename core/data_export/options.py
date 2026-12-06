from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ExportOptions:
    packages: list[str]
    formats: list[str]
    date_from: datetime
    date_to: datetime
    sensor_ids: list[int] = field(default_factory=list)
    municipality_id: int | None = None
    user_id: str = ''
    installation_id: str = ''
    include_reading_raw_data: bool = False


@dataclass
class PackageSheet:
    name: str
    headers: list[str]
    rows: list[list]