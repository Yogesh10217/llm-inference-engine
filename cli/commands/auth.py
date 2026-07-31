import typer
from cli.profiles import load_config, save_config, Profile
from cli.output import print_success, print_error
from cli.utils import get_client

app = typer.Typer(help="Authentication commands.")

@app.command("login")
def login(
    profile_name: str = typer.Option("default", "--profile", "-p", help="Profile name to login to"),
    base_url: str = typer.Option(..., prompt="Base URL"),
    api_key: str = typer.Option(..., prompt="API Key", hide_input=True)
):
    """Login to an environment and save the profile."""
    config = load_config()
    profile = Profile(name=profile_name, base_url=base_url, api_key=api_key)
    config.profiles[profile_name] = profile
    config.active_profile = profile_name
    save_config(config)
    print_success(f"Logged into profile '{profile_name}' successfully.")

@app.command("logout")
def logout(profile_name: str = typer.Option("default", "--profile", "-p", help="Profile name to logout of")):
    """Logout and clear credentials for a profile."""
    config = load_config()
    if profile_name in config.profiles:
        profile = config.profiles[profile_name]
        profile.api_key = None
        save_config(config)
        print_success(f"Logged out of profile '{profile_name}'.")
    else:
        print_error(f"Profile '{profile_name}' not found.")
        raise typer.Exit(code=1)

@app.command("whoami")
def whoami():
    """Check current authentication status."""
    config = load_config()
    profile = config.profiles.get(config.active_profile)
    if not profile or not profile.api_key:
        print_error("Not logged in. Please run `llm-engine auth login`.")
        raise typer.Exit(code=1)
    
    # Try to validate token via health or user endpoint
    try:
        client = get_client()
        res = client.providers.health()
        print_success(f"Authenticated as '{profile.name}' against {profile.base_url}")
    except Exception as e:
        print_error(f"Authentication verification failed: {e}")
        raise typer.Exit(code=1)
