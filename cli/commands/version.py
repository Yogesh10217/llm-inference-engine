import typer
import httpx
from cli.profiles import get_active_profile
from cli.output import print_output

CLI_VERSION = "0.1.0"
SDK_VERSION = "0.1.0"

app = typer.Typer(help="Version information.")

@app.command("show")
def show(fmt: str = typer.Option("table", "--output", "-o", help="Output format (json, yaml, table)")):
    """Show CLI, SDK, and Gateway version information."""
    profile = get_active_profile()
    headers = {}
    if profile.api_key:
        headers["Authorization"] = f"Bearer {profile.api_key}"

    gateway_version = "unavailable"
    api_version = "unavailable"

    try:
        with httpx.Client(base_url=profile.base_url, headers=headers, timeout=5) as client:
            r = client.get("/health")
            if r.status_code == 200:
                data = r.json()
                gateway_version = data.get("version", "unknown")
                api_version = data.get("api_version", "v1")
    except Exception:
        pass

    info = {
        "cli_version": CLI_VERSION,
        "sdk_version": SDK_VERSION,
        "gateway_version": gateway_version,
        "api_version": api_version,
        "profile": profile.name,
        "base_url": profile.base_url,
    }
    print_output(info, fmt)
