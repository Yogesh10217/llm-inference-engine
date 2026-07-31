import typer
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Routing commands.")

@app.command("config")
def config(fmt: str = typer.Option("json", "--output", "-o", help="Output format")):
    """Get routing configuration."""
    client = get_client()
    try:
        response = client.routing.get()
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
