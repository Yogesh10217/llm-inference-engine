"""
LLM Inference Engine CLI

A production-grade, cross-platform CLI for interacting with the LLM Inference Engine.
All commands communicate with the live gateway REST APIs through the Python SDK.
"""
import typer
from typing import Optional

from cli.commands import auth, chat, models, providers, plugins, routing, tracing, deploy, doctor, config, version, sdk, intelligence

app = typer.Typer(
    name="llm-engine",
    help="LLM Inference Engine CLI -- production-grade tool for managing your inference platform.",
    rich_markup_mode="rich",
    no_args_is_help=True,
    add_completion=True,
)

# ── Register subcommand groups ──────────────────────────────────────────────
app.add_typer(auth.app,      name="auth",      help="Authentication and login commands.")
app.add_typer(chat.app,      name="chat",      help="Chat completion and streaming commands.")
app.add_typer(models.app,    name="models",    help="Model management commands.")
app.add_typer(providers.app, name="providers", help="Provider management commands.")
app.add_typer(plugins.app,   name="plugins",   help="Plugin management commands.")
app.add_typer(routing.app,   name="routing",   help="Routing configuration commands.")
app.add_typer(tracing.app,   name="tracing",   help="Tracing and observability commands.")
app.add_typer(deploy.app,    name="deploy",    help="Deployment and provisioning commands.")
app.add_typer(doctor.app,    name="doctor",    help="Diagnostics and health commands.")
app.add_typer(config.app,    name="config",    help="Configuration and profile management.")
app.add_typer(version.app,   name="version",   help="Version information.")
app.add_typer(sdk.app,       name="sdk",       help="SDK information and documentation.")
app.add_typer(intelligence.app, name="intelligence", help="Intelligence management commands.")

@app.callback()
def main(
    ctx: typer.Context,
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output."),
    profile: Optional[str] = typer.Option(None, "--profile", "-p", help="Profile to use for this command."),
):
    """
    LLM Inference Engine CLI.

    Use [bold]--help[/bold] on any subcommand for more details.
    """
    if profile:
        # Override active profile for this invocation
        from cli.profiles import load_config, save_config
        config_data = load_config()
        if profile in config_data.profiles:
            config_data.active_profile = profile
            # Don't persist — just set in memory for this run
        else:
            typer.echo(f"[red]Profile '{profile}' not found.[/red]", err=True)
            raise typer.Exit(code=1)

    if verbose:
        typer.echo(f"[dim]Verbose mode enabled[/dim]")


if __name__ == "__main__":
    app()
