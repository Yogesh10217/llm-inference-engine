import json
import sys
import yaml
from rich.console import Console
from rich.table import Table
from rich.markdown import Markdown
from typing import Any, Dict, List

console = Console(highlight=True)

def print_output(data: Any, fmt: str = "json"):
    if fmt == "json":
        console.print_json(json.dumps(data))
    elif fmt == "yaml":
        console.print(yaml.safe_dump(data))
    elif fmt == "table":
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            table = Table(show_header=True, header_style="bold magenta")
            keys = data[0].keys()
            for key in keys:
                table.add_column(str(key))
            for item in data:
                table.add_row(*[str(item.get(k, "")) for k in keys])
            console.print(table)
        elif isinstance(data, dict):
            table = Table(show_header=True, header_style="bold magenta")
            table.add_column("Key")
            table.add_column("Value")
            for k, v in data.items():
                table.add_row(str(k), str(v))
            console.print(table)
        else:
            console.print(str(data))
    elif fmt == "markdown":
        if isinstance(data, dict) or isinstance(data, list):
            md_content = f"```json\n{json.dumps(data, indent=2)}\n```"
            console.print(Markdown(md_content))
        else:
            console.print(Markdown(str(data)))
    else:
        console.print(str(data))

def print_error(msg: str):
    console.print(f"[bold red]Error:[/bold red] {msg}")

def print_success(msg: str):
    console.print(f"[bold green]Success:[/bold green] {msg}")
