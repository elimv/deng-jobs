import click
import yaml
from typing import Dict


@click.command(help="This command merges the yaml files")
@click.argument("yaml_files", type=click.File("r"), nargs=-1)
@click.argument("output_file", type=click.File("w+"), nargs=1)
def main(yaml_files, output_file):
    yaml_merged_dict = {}
    for yaml_file in yaml_files:
        yaml_dict = yaml.safe_load(yaml_file) or {}
        yaml_merged_dict = merge_dictionary(yaml_merged_dict, yaml_dict)

    yaml.safe_dump(yaml_merged_dict, output_file)


def merge_dictionary(main_dict: Dict, to_be_appended_dict: Dict):
    for key in to_be_appended_dict.keys():
        if key not in main_dict.keys():
            main_dict[key] = to_be_appended_dict[key]
        elif isinstance(main_dict[key], dict) and isinstance(to_be_appended_dict[key], dict):
            main_dict[key] = merge_dictionary(main_dict[key], to_be_appended_dict[key])
        elif isinstance(main_dict[key], list) and isinstance(to_be_appended_dict[key], list):
            main_dict[key].extend(to_be_appended_dict[key])
    return main_dict


if __name__ == "__main__":
    main()
