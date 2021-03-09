#!/usr/bin/env python
import click
import sys
import yaml
from contextlib import redirect_stdout
from textwrap import indent
from typing import Any, Dict, List


@click.command()
@click.argument(
    "yaml_files_paths",
    nargs=-1,
    type=click.Path(dir_okay=False, readable=True, exists=True),
)
def main(yaml_files_paths: List[str]):
    errors = {}
    for yaml_file_path in yaml_files_paths:
        try:
            _ = _load_yaml(yaml_file_path)
        except yaml.YAMLError as exc:
            errors[yaml_file_path] = str(exc)

    _print_summary(errors)
    sys.exit(bool(errors))


def _load_yaml(yaml_file_path: str) -> Any:
    with open(yaml_file_path, "r") as stream:
        data = yaml.safe_load(stream)
    return data


def _print_summary(errors: Dict[str, str]) -> None:
    output_stream = sys.stderr if len(errors) else sys.stdout
    with redirect_stdout(output_stream):
        print(f"Found {len(errors)} invalid YAML files!")
        for filename, error_message in errors.items():
            print(f"Error parsing YAML file '{filename}':")
            print(indent(f"{error_message}", prefix="  | "))


if __name__ == "__main__":
    main()
