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
    """name = Dateiname/Slug; title = Anzeige (Excel-Blatt, PDF-Überschrift)."""

    name: str
    headers: list[str]
    rows: list[list]
    title: str = ''
    pdf_column_indices: list[int] | None = None
    pdf_landscape: bool = False

    def __post_init__(self) -> None:
        if not self.title:
            self.title = self.name

    def pdf_table(self) -> tuple[list[str], list[list]]:
        if not self.pdf_column_indices:
            return self.headers, self.rows
        idx = self.pdf_column_indices
        headers = [self.headers[i] for i in idx if i < len(self.headers)]
        rows = [
            [row[i] if i < len(row) else '' for i in idx]
            for row in self.rows
        ]
        return headers, rows