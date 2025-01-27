import pytest

from python.bluesky.models.bluesky_report import BlueSkyReportConfig


def test_no_duplicate_columns_allowed():
    with pytest.raises(ValueError):
        BlueSkyReportConfig(
            type="oracle_rna",
            name="test",
            description="test",
            environment="development",
            source={"bucket": {"development": "test", "staging": "test", "production": "test"}},
            destination={
                "database": {"development": "test", "staging": "test", "production": "test"},
                "database_schema": "test",
                "table": "test",
            },
            columns=[
                {"name": "test", "type": "test", "description": "test"},
                {"name": "test", "type": "test", "description": "test"},
            ],
        )
