import typer
from cli.output import print_output, print_error
from cli.profiles import load_config, save_config, Profile

app = typer.Typer(help="Configuration and profile management commands.")

profile_app = typer.Typer(help="Profile management.")
app.add_typer(profile_app, name="profile")

@profile_app.command("list")
def profile_list(fmt: str = typer.Option("table", "--output", "-o", help="Output format")):
    """List all configured profiles."""
    config = load_config()
    profiles_data = []
    for name, profile in config.profiles.items():
        profiles_data.append({
            "name": name,
            "base_url": profile.base_url,
            "active": "✔" if name == config.active_profile else "",
            "has_key": "Yes" if profile.api_key else "No",
        })
    print_output(profiles_data, fmt)

@profile_app.command("use")
def profile_use(name: str = typer.Argument(..., help="Profile name to activate")):
    """Switch to a different profile."""
    config = load_config()
    if name not in config.profiles:
        print_error(f"Profile '{name}' not found. Use `profile add` to create it.")
        raise typer.Exit(code=1)
    config.active_profile = name
    save_config(config)
    typer.echo(f"[green]Switched to profile '{name}'.[/green]")

@profile_app.command("add")
def profile_add(
    name: str = typer.Argument(..., help="New profile name"),
    base_url: str = typer.Option("http://localhost:8000", "--url", help="Base URL for this profile"),
    api_key: str = typer.Option("", "--api-key", help="API key"),
    organization_id: str = typer.Option("", "--org-id", help="Organization ID"),
):
    """Add a new profile."""
    config = load_config()
    config.profiles[name] = Profile(
        name=name,
        base_url=base_url,
        api_key=api_key or None,
        organization_id=organization_id or None,
    )
    save_config(config)
    typer.echo(f"Profile '{name}' added.")

@profile_app.command("remove")
def profile_remove(name: str = typer.Argument(..., help="Profile name to remove")):
    """Remove a profile."""
    config = load_config()
    if name == "default":
        print_error("Cannot remove the default profile.")
        raise typer.Exit(code=1)
    if name not in config.profiles:
        print_error(f"Profile '{name}' not found.")
        raise typer.Exit(code=1)
    del config.profiles[name]
    if config.active_profile == name:
        config.active_profile = "default"
    save_config(config)
    typer.echo(f"Profile '{name}' removed.")

@app.command("show")
def config_show(fmt: str = typer.Option("yaml", "--output", "-o", help="Output format")):
    """Show current configuration."""
    config = load_config()
    print_output(config.model_dump(), fmt)
