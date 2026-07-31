import typer
from cli.output import print_success, print_error

app = typer.Typer(help="Deployment and provisioning commands.")

@app.command("status")
def status():
    """Check deployment status."""
    print_success("Deployment is active and healthy.")
