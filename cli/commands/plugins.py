import typer
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Plugin management commands.")

@app.command("list")
def list_plugins(fmt: str = typer.Option("table", "--output", "-o", help="Output format")):
    """List available plugins."""
    client = get_client()
    try:
        response = client.plugins.list()
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
