import yaml
from collections import Counter
from pathlib import Path
from pydantic import BaseModel, Field, validator
from typing import List, Literal, Self

REPORT_SCHEMA_DIRECTORY = Path(__file__).parent.parent / "schemas"


class Database(BaseModel):
    development: str
    staging: str
    production: str

    class Config:
        anystr_upper = True


class Destination(BaseModel):
    database: Database
    database_schema: str = Field(uppercase=True)
    table: str

    class Config:
        anystr_upper = True


class Bucket(BaseModel):
    development: str
    staging: str
    production: str


class Source(BaseModel):
    bucket: Bucket


class Column(BaseModel):
    name: str
    type: str
    description: str = Field(min_length=5)


class BlueSkyReportConfig(BaseModel):
    type: Literal["oracle_rna", "marriott_fdf"]
    name: str = Field(min_length=3)
    description: str = Field(min_length=10)
    environment: Literal["development", "staging", "production"]
    source: Source
    destination: Destination
    columns: List[Column]

    @validator("name")
    def disallow_reserved_sample_name(cls, name: str) -> str:
        if name == "sample_report":
            raise ValueError("Name 'sample_report' is reserved")
        return name

    @validator("columns")
    def columns_are_unique(cls, columns: List[Column]) -> List[Column]:
        column_counter: Counter = Counter()
        for column in columns:
            column_counter[column.name] += 1
        if column_counter.total() != len(columns):
            raise ValueError(
                "Duplicate columns found: ",
                [
                    f"column: {column}, count: {count}"
                    for column, count in column_counter.items()
                    if count > 1
                ],
            )

        return columns

    @classmethod
    def from_report_name(
        cls, report_name: str, environment: Literal["development", "staging", "production"]
    ) -> Self:
        extensions = ["yaml", "yml"]
        reports: List[Path] = []
        for extension in extensions:
            reports.extend(list(REPORT_SCHEMA_DIRECTORY.glob(f"{report_name}.{extension}")))
        if len(list(reports)) == 0:
            raise FileNotFoundError(f"Report {report_name} not found")
        if len(reports) > 1:
            raise ValueError(f"Multiple reports with name {report_name} found!")
        report_file_path = reports[0]
        with open(report_file_path, "r") as file:
            report_schema = yaml.safe_load(file)
        return cls(**report_schema, environment=environment, name=report_name)

    @property
    def target_database(self) -> str:
        return getattr(self.destination.database, self.environment)

    @property
    def target_schema_fqn(self) -> str:
        return f"{self.target_database}.{self.destination.database_schema}"

    @property
    def target_table_fqn(self) -> str:
        return f"{self.target_schema_fqn}.{self.destination.table}"

    @property
    def staging_table_name(self) -> str:
        return f"{self.destination.table}_STAGING"

    @property
    def staging_table_fqn(self) -> str:
        return f"{self.target_schema_fqn}.{self.staging_table_name}"

    @property
    def source_bucket(self) -> str:
        return getattr(self.source.bucket, self.environment)

    @property
    def report_file_path(self) -> Path:
        return REPORT_SCHEMA_DIRECTORY / f"{self.name}.yaml"

    def write_yaml_to_report_file_path(self) -> None:
        with open(self.report_file_path, "w") as file:
            yaml.dump(self.dict(exclude={"name", "environment"}), file)
