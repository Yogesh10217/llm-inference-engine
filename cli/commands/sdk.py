import typer
from cli.output import print_output

app = typer.Typer(help="SDK information and documentation commands.")

@app.command("info")
def info(fmt: str = typer.Option("yaml", "--output", "-o", help="Output format")):
    """Show SDK information and available language bindings."""
    data = {
        "python": {
            "version": "0.1.0",
            "location": "sdk/python/",
            "install": "pip install -e sdk/python/"
        },
        "typescript": {
            "version": "0.1.0",
            "location": "sdk/typescript/",
            "install": "npm install ./sdk/typescript"
        },
        "go": {
            "version": "0.1.0",
            "location": "sdk/go/",
            "install": "go get ./sdk/go"
        }
    }
    print_output(data, fmt)

@app.command("openapi")
def openapi(
    base_url: str = typer.Option("http://localhost:8000", "--url", help="Gateway base URL"),
    fmt: str = typer.Option("json", "--output", "-o", help="Output format")
):
    """Fetch OpenAPI spec from the live gateway."""
    import httpx
    try:
        response = httpx.get(f"{base_url}/openapi.json", timeout=10)
        response.raise_for_status()
        print_output(response.json(), fmt)
    except Exception as e:
        typer.echo(f"Error fetching OpenAPI spec: {e}", err=True)
        raise typer.Exit(code=1)
