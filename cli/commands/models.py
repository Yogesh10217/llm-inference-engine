import typer
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Model management commands.")

@app.command("list")
def list_models(fmt: str = typer.Option("table", "--output", "-o", help="Output format")):
    """List available models."""
    client = get_client()
    try:
        response = client.models.list()
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
