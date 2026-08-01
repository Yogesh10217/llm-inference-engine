import typer
import httpx
from typing import Optional
from cli.profiles import get_active_profile
from cli.output import print_output

app = typer.Typer(help="Intelligence management commands.")

def _get_client():
    profile = get_active_profile()
    headers = {"Authorization": f"Bearer {profile.api_key}"} if profile.api_key else {}
    return httpx.Client(base_url=f"{profile.url}/v1", headers=headers)

@app.command("providers")
def list_providers(fmt: str = typer.Option("json", "--format", help="Output format (json, yaml, table, markdown)")):
    """List intelligence providers from catalog."""
    with _get_client() as client:
        r = client.get("/intelligence/providers")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("scores")
def list_scores(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List current provider dynamic scores."""
    with _get_client() as client:
        r = client.get("/intelligence/provider-ranking")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("experiments")
def list_experiments(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List active A/B experiments."""
    with _get_client() as client:
        r = client.get("/intelligence/experiments")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("canary")
def list_canaries(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List active canary rollouts."""
    with _get_client() as client:
        r = client.get("/intelligence/canary")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("feedback")
def list_feedback(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List recent human feedback."""
    with _get_client() as client:
        r = client.get("/intelligence/feedback")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("history")
def list_history(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List routing decision history."""
    with _get_client() as client:
        r = client.get("/intelligence/history")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("policies")
def list_policies(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List configured routing policies."""
    with _get_client() as client:
        r = client.get("/intelligence/policies")
        r.raise_for_status()
        print_output(r.json(), fmt)

@app.command("provider-health")
def list_health(fmt: str = typer.Option("json", "--format", help="Output format")):
    """List provider health status."""
    with _get_client() as client:
        r = client.get("/intelligence/provider-health")
        r.raise_for_status()
        print_output(r.json(), fmt)
