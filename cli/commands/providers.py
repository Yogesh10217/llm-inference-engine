import typer
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Provider management commands.")

@app.command("health")
def health(fmt: str = typer.Option("json", "--output", "-o", help="Output format")):
    """Check providers health."""
    client = get_client()
    try:
        response = client.providers.health()
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
