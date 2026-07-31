import typer
from typing import Optional
from cli.utils import get_client
from cli.output import print_output, print_error

app = typer.Typer(help="Chat and generation commands.")

@app.command("create")
def create(
    model: str = typer.Option(..., "--model", "-m", help="Model name to use"),
    message: str = typer.Option(..., "--message", "-msg", help="Message to send"),
    system_prompt: Optional[str] = typer.Option(None, "--system", "-s", help="System prompt"),
    fmt: str = typer.Option("json", "--output", "-o", help="Output format (json, yaml, table, markdown)")
):
    """Create a chat completion."""
    client = get_client()
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": message})
    
    try:
        response = client.chat(model=model, messages=messages, stream=False)
        print_output(response, fmt)
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)

@app.command("stream")
def stream(
    model: str = typer.Option(..., "--model", "-m", help="Model name to use"),
    message: str = typer.Option(..., "--message", "-msg", help="Message to send"),
    system_prompt: Optional[str] = typer.Option(None, "--system", "-s", help="System prompt")
):
    """Stream a chat completion."""
    client = get_client()
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": message})
    
    try:
        stream_gen = client.chat(model=model, messages=messages, stream=True)
        import sys
        for chunk in stream_gen:
            import json
            try:
                data = json.loads(chunk)
                content = data.get("choices", [{}])[0].get("delta", {}).get("content", "")
                if content:
                    typer.echo(content, nl=False)
            except json.JSONDecodeError:
                pass
        typer.echo() # Newline at end
    except Exception as e:
        print_error(str(e))
        raise typer.Exit(code=1)
