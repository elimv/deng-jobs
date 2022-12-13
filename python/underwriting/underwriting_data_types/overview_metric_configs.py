import pydantic
from typing import Any, Dict, List, Optional


class FieldType(pydantic.BaseModel):
    name: str
    null_values: List[str] = []


class Field(pydantic.BaseModel):
    name: str
    type: str
    database_column_name: Optional[str]
    null_values: List[str] = []
    configurations: Dict[str, Any] = {}


class OverviewMetricConfigurations(pydantic.BaseModel):
    field_types: List[FieldType]
    fields: List[Field]

    @property
    def field_names(self) -> List[str]:
        field_names = [field.name for field in self.fields]
        return field_names

    def is_field_expected(self, field_name: str) -> bool:
        number_of_matching_fields = len(self.get_fields_by_name(field_name))
        return bool(number_of_matching_fields)

    def get_field_type(self, field_name: str) -> FieldType:
        field = self._get_field_by_name(field_name)
        return self._get_field_type_by_name(field.type)

    def get_field_configurations(self, field_name: str) -> Dict[str, Any]:
        field = self._get_field_by_name(field_name)
        return field.configurations

    def get_fields_by_name(self, field_name: str) -> List[Field]:
        fields = [field for field in self.fields if field.name == field_name]
        return fields

    def _get_field_by_name(self, field_name: str) -> Field:
        fields = self._get_fields()
        return fields[field_name]

    def _get_fields(self) -> Dict[str, Field]:
        fields = {field.name: field for field in self.fields}
        return fields

    def get_null_values_for_field(self, field: Field) -> List[str]:
        field_type = self.get_field_type(field.name)

        null_values = ["NULL"] + field.null_values + field_type.null_values
        return null_values

    def _get_field_type_by_name(self, type_name: str) -> FieldType:
        types = self._get_field_types()
        return types[type_name]

    def _get_field_types(self) -> Dict[str, FieldType]:
        field_types = {field_type.name: field_type for field_type in self.field_types}
        return field_types
