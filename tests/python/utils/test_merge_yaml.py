import click.testing
import yaml

from python.utils.merge_yaml import main as merge_yaml
from python.utils.merge_yaml import merge_dictionary


def test_merge_dictionary_lists():
    dict_main = {
        "packages": [
            {
                "git": "https://github.com/Flatbook/testing.git",
                "subdirectory": "core_data_models_legacy",
                "revision": "master",
            }
        ]
    }
    dict_other = {
        "packages": [{"git": "https://github.com/Flatbook/testing_2.git", "revision": "master"}]
    }
    dict_expected = {
        "packages": [
            {
                "git": "https://github.com/Flatbook/testing.git",
                "subdirectory": "core_data_models_legacy",
                "revision": "master",
            },
            {"git": "https://github.com/Flatbook/testing_2.git", "revision": "master"},
        ]
    }

    dict_merged = merge_dictionary(dict_main, dict_other)
    assert dict_expected == dict_merged


def test_merge_dictionary_dicts():
    dict_main = {
        "staging": {
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {"dest_database": "dwh", "s3_bucket": "sonder-datalake-production"},
    }
    dict_other = {
        "staging": {"page_on_failure": False, "config_env": "dev"},
        "production": {"page_on_failure": True, "config_env": "prod", "email_on_failure": True},
        "dev": {"page_on_failure": False, "config_env": "dev"},
    }
    dict_expected = {
        "staging": {
            "page_on_failure": False,
            "config_env": "dev",
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {
            "page_on_failure": True,
            "config_env": "prod",
            "email_on_failure": True,
            "dest_database": "dwh",
            "s3_bucket": "sonder-datalake-production",
        },
        "dev": {"page_on_failure": False, "config_env": "dev"},
    }
    dict_merged = merge_dictionary(dict_main, dict_other)
    assert dict_expected == dict_merged


def test_merge_dictionary_empty_dict():
    dict_main = {}
    dict_other = {
        "staging": {
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {"dest_database": "dwh", "s3_bucket": "sonder-datalake-production"},
    }
    dict_expected = {
        "staging": {
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {"dest_database": "dwh", "s3_bucket": "sonder-datalake-production"},
    }
    dict_merged = merge_dictionary(dict_main, dict_other)
    assert dict_expected == dict_merged


def test_merge_yamls(tmp_path):
    dict_main = {
        "staging": {
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {"dest_database": "dwh", "s3_bucket": "sonder-datalake-production"},
    }
    dict_other = {
        "staging": {"page_on_failure": False, "config_env": "dev"},
        "production": {"page_on_failure": True, "config_env": "prod", "email_on_failure": True},
        "dev": {"page_on_failure": False, "config_env": "dev"},
    }
    dict_expected = {
        "staging": {
            "page_on_failure": False,
            "config_env": "dev",
            "email_on_failure": False,
            "dest_database": "dwh_stage",
            "s3_bucket": "sonder-datalake-production",
        },
        "production": {
            "page_on_failure": True,
            "config_env": "prod",
            "email_on_failure": True,
            "dest_database": "dwh",
            "s3_bucket": "sonder-datalake-production",
        },
        "dev": {"page_on_failure": False, "config_env": "dev"},
    }

    test1_filepath = tmp_path / "test_yaml_file1.yml"
    with open(test1_filepath, "w+") as stream:
        yaml.safe_dump(dict_main, stream)

    test2_filepath = tmp_path / "test_yaml_file2.yml"
    with open(test2_filepath, "w+") as stream:
        yaml.safe_dump(dict_other, stream)

    runner = click.testing.CliRunner()
    result = runner.invoke(
        merge_yaml,
        [str(test1_filepath), str(test2_filepath), str(test1_filepath)],
        catch_exceptions=False,
    )

    assert result.exit_code == 0

    with open(test1_filepath, "r") as stream:
        dict_merged = yaml.safe_load(stream)

    assert dict_merged == dict_expected
