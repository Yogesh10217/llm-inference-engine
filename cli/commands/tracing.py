import typer
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Tracing commands.")

@app.command("status")
def status(fmt: str = typer.Option("json", "--output", "-o", help="Output format")):
    """Get tracing status."""
    client = get_client()
    try:
        response = client.tracing.status()
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
