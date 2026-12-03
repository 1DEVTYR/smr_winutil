import click
from openjarvis.cli.serve import serve
from openjarvis.cli.daemon_cmd import status, stop


@click.group()
def cli():
    """OpenJarvis local API engine."""


cli.add_command(serve)
cli.add_command(status)
cli.add_command(stop)


if __name__ == "__main__":
    cli()
