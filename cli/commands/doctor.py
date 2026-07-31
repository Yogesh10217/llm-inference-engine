import typer
import httpx
from rich.console import Console
from rich.table import Table
from typing import Optional
from cli.profiles import get_active_profile

console = Console()
app = typer.Typer(help="Diagnostics — verify API, providers, models, plugins, auth, and configuration.")


def _check(label: str, fn) -> bool:
    try:
        fn()
        console.print(f"  [green][OK][/green] {label}")
        return True
    except Exception as e:
        console.print(f"  [red][FAIL][/red] {label} -- {e}")
        return False


@app.command("run")
def run(
    base_url: Optional[str] = typer.Option(None, "--url", help="Override gateway base URL"),
    fmt: str = typer.Option("plain", "--output", "-o", help="Output format (plain, json)")
):
    """
    Run full diagnostics against the LLM Inference Engine gateway.

    Checks: API health, providers, models, plugins, routing, tracing, auth, and configuration.
    """
    profile = get_active_profile()
    url = base_url or profile.base_url
    headers = {}
    if profile.api_key:
        headers["Authorization"] = f"Bearer {profile.api_key}"

    results = {}
    console.rule("[bold cyan]LLM Engine Doctor[/bold cyan]")
    console.print(f"  [dim]Gateway:[/dim] {url}")
    console.print(f"  [dim]Profile:[/dim] {profile.name}")
    console.print()

    with httpx.Client(base_url=url, headers=headers, timeout=10) as client:
        # API Health
        def check_health():
            r = client.get("/health")
            r.raise_for_status()
        results["api_health"] = _check("API Health", check_health)

        # Readiness
        def check_ready():
            r = client.get("/health/ready")
            r.raise_for_status()
        results["api_ready"] = _check("API Ready", check_ready)

        # Liveness
        def check_live():
            r = client.get("/health/live")
            r.raise_for_status()
        results["api_live"] = _check("API Live", check_live)

        # Models endpoint
        def check_models():
            r = client.get("/v1/models")
            r.raise_for_status()
        results["models"] = _check("Models Endpoint", check_models)

        # Providers
        def check_providers():
            r = client.get("/v1/health")
            r.raise_for_status()
        results["providers"] = _check("Providers", check_providers)

        # Plugins
        def check_plugins():
            r = client.get("/v1/plugins")
            r.raise_for_status()
        results["plugins"] = _check("Plugins", check_plugins)

        # Routing
        def check_routing():
            r = client.get("/v1/routing")
            r.raise_for_status()
        results["routing"] = _check("Routing Config", check_routing)

        # Tracing
        def check_tracing():
            r = client.get("/v1/tracing")
            r.raise_for_status()
        results["tracing"] = _check("Tracing", check_tracing)

        # Auth
        def check_auth():
            if not profile.api_key:
                raise ValueError("No API key configured in active profile")
        results["auth"] = _check("Authentication", check_auth)

        # Config
        def check_config():
            if not profile.base_url:
                raise ValueError("No base_url in active profile")
        results["config"] = _check("Configuration", check_config)

    console.print()
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    color = "green" if passed == total else "yellow" if passed > total // 2 else "red"
    console.print(f"[bold {color}]  {passed}/{total} checks passed[/bold {color}]")

    if fmt == "json":
        import json
        typer.echo(json.dumps(results, indent=2))

    if passed < total:
        raise typer.Exit(code=1)
