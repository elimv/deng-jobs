import click
import os
import yaml
from jinja2 import DebugUndefined, Environment, FileSystemLoader
from pathlib import Path


@click.option("--path", "-P", help="The directory of the yaml files to change")
@click.option(
    "--build_env",
    type=click.Choice(["staging", "production"], case_sensitive=False),
    help='Which environment this is using. Should be either "staging" or "production"',
)
@click.option("--git_sha", help="SHA1 of the git commit")
@click.command(help="Use jinja template to replace the variables")
def expand(path, build_env, git_sha):

    # make path absolute:
    abspath = os.path.abspath(path)
    print("Checking in directory %s" % (abspath))

    file_loader = FileSystemLoader(abspath)
    env = Environment(loader=file_loader, undefined=DebugUndefined)

    output_dir = os.path.join(Path(abspath).parent, "jobs_rendered")
    if not os.path.exists(output_dir):
        os.mkdir(output_dir)

    # loop through each file in the directory
    for item in os.listdir(abspath):
        if os.path.isfile(os.path.join(abspath, item)):
            filename = item
            print("Processing {file}".format(file=filename))
            tm = env.get_template(filename)
            # read the yml file in the env dir:
            base = os.path.splitext(filename)[0]

            env_file = os.path.join(abspath + "/env", base + "_env.yml")

            print("env file: {envfile}".format(envfile=env_file))

            if os.path.exists(env_file):
                with open(env_file, "r") as f:
                    values = yaml.safe_load(f)
                    output = tm.render(env=values[build_env], prefix=build_env, commit_sha1=git_sha)

                output_file_name = os.path.join(output_dir, filename)

                with open(output_file_name, "w") as f:
                    f.write(output)
                    f.flush()
            else:
                # make a copy of the file
                pass


if __name__ == "__main__":
    expand()
