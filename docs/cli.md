# LLM Inference Engine CLI

A production-grade, cross-platform command-line interface for managing and interacting with the LLM Inference Engine gateway.

---

## Table of Contents

1. [Installation](#installation)
2. [Authentication](#authentication)
3. [Quick Start](#quick-start)
4. [Profile Management](#profile-management)
5. [Command Reference](#command-reference)
6. [Output Formats](#output-formats)
7. [Streaming Examples](#streaming-examples)
8. [Shell Completion](#shell-completion)
9. [Troubleshooting](#troubleshooting)
10. [CI Usage](#ci-usage)
11. [Architecture](#architecture)

---

## Installation

### From source (recommended during development)

```bash
# Clone and install in editable mode
pip install -e ".[dev]"

# Verify
llm-engine --help
```

### Dependencies installed automatically
- `typer>=0.12.3` — CLI framework
- `rich>=13.7.1` — Colored output and tables
- `pyyaml>=6.0.1` — YAML output support
- `httpx>=0.27.0` — HTTP client for the Python SDK

---

## Authentication

The CLI uses profile-based authentication. Credentials are stored locally in `~/.llm-engine/config.yaml`.

### Login

```bash
llm-engine auth login
# Prompts for: Base URL, API Key
```

### Logout

```bash
llm-engine auth logout
```

### Whoami

```bash
llm-engine auth whoami
```

### Supported credential types

| Type | How to provide |
|------|---------------|
| API Key | `--api-key` flag or login prompt |
| Bearer Token | Stored as API key, prefixed `Bearer` |
| Organization ID | `--org-id` flag on profile add |

---

## Quick Start

```bash
# 1. Login
llm-engine auth login --profile dev --base-url http://localhost:8000 --api-key my-key

# 2. Check health
llm-engine doctor run

# 3. List models
llm-engine models list

# 4. Chat
llm-engine chat create --model gpt-4 --message "Explain transformers in one sentence"

# 5. Stream
llm-engine chat stream --model gpt-4 --message "Write a haiku about machine learning"
```

---

## Profile Management

Profiles allow you to manage multiple environments (dev, staging, production).

### List profiles

```bash
llm-engine config profile list
```

### Add a profile

```bash
llm-engine config profile add staging \
  --url https://staging.example.com \
  --api-key staging-api-key \
  --org-id my-org
```

### Switch profile

```bash
llm-engine config profile use production
```

### Use a specific profile for one command

```bash
llm-engine --profile staging models list
```

### Remove a profile

```bash
llm-engine config profile remove staging
```

### Show current configuration

```bash
llm-engine config show
```

---

## Command Reference

### Auth

```
llm-engine auth login    # Login and save credentials
llm-engine auth logout   # Clear credentials
llm-engine auth whoami   # Verify current auth status
```

### Chat

```
llm-engine chat create --model MODEL --message MSG [--system PROMPT] [--output FORMAT]
llm-engine chat stream  --model MODEL --message MSG [--system PROMPT]
```

### Models

```
llm-engine models list [--output FORMAT]
```

### Providers

```
llm-engine providers health [--output FORMAT]
```

### Plugins

```
llm-engine plugins list [--output FORMAT]
```

### Routing

```
llm-engine routing config [--output FORMAT]
```

### Tracing

```
llm-engine tracing status [--output FORMAT]
```

### Deploy

```
llm-engine deploy status
```

### Doctor

```
llm-engine doctor run [--url URL] [--output FORMAT]
```

Checks performed:
- ✔ API Health (`/health`)
- ✔ API Ready (`/health/ready`)
- ✔ API Live (`/health/live`)
- ✔ Models Endpoint (`/v1/models`)
- ✔ Providers (`/v1/health`)
- ✔ Plugins (`/v1/plugins`)
- ✔ Routing Config (`/v1/routing`)
- ✔ Tracing (`/v1/tracing`)
- ✔ Authentication (API key presence)
- ✔ Configuration (profile validity)

### Version

```
llm-engine version show [--output FORMAT]
```

Shows CLI version, SDK version, gateway version, and API version.

### SDK

```
llm-engine sdk info [--output FORMAT]         # Show SDK language binding info
llm-engine sdk openapi [--url URL] [--output FORMAT]  # Fetch live OpenAPI spec
```

---

## Output Formats

All list and detail commands support `--output` / `-o`:

| Format | Description |
|--------|-------------|
| `json` | Machine-readable JSON |
| `yaml` | Human-readable YAML |
| `table` | Rich formatted table |
| `markdown` | Markdown formatted output |

### Examples

```bash
# Get model list as JSON (pipe to jq)
llm-engine models list --output json | jq '.[].id'

# Get provider health as YAML
llm-engine providers health --output yaml

# Get config as table
llm-engine config show --output table
```

---

## Streaming Examples

The `chat stream` command uses SSE (Server-Sent Events) and prints tokens as they arrive:

```bash
# Basic streaming
llm-engine chat stream --model gpt-4 --message "Tell me a story"

# With system prompt
llm-engine chat stream \
  --model gpt-4 \
  --system "You are a helpful coding assistant." \
  --message "Write a Python function to parse JSON"

# Redirect stream output to file
llm-engine chat stream --model gpt-4 --message "Explain Docker" > output.txt
```

---

## Shell Completion

Shell completion is provided automatically via Typer:

```bash
# Bash
llm-engine --install-completion bash

# Zsh
llm-engine --install-completion zsh

# Fish
llm-engine --install-completion fish

# PowerShell
llm-engine --install-completion powershell
```

---

## Troubleshooting

### Connection refused

```
Error: Connection refused at http://localhost:8000
```
→ Make sure the gateway is running: `uvicorn app.main:app --reload`

### 401 Unauthorized

```
Error: 401 Unauthorized
```
→ Re-run `llm-engine auth login` or check your API key.

### Profile not found

```
Error: Profile 'production' not found.
```
→ Run `llm-engine config profile add production --url https://...`

### Run diagnostics

```bash
llm-engine doctor run
```

---

## CI Usage

The CLI can be used in CI/CD pipelines for automated checks:

```yaml
# GitHub Actions example
- name: Health Check
  run: |
    pip install -e "."
    llm-engine auth login --profile ci --base-url $GATEWAY_URL --api-key $API_KEY
    llm-engine doctor run
    llm-engine models list --output json
  env:
    GATEWAY_URL: ${{ secrets.GATEWAY_URL }}
    API_KEY: ${{ secrets.LLM_API_KEY }}
```

For non-interactive use in CI, set environment variables:

```bash
export LLM_ENGINE_BASE_URL=https://api.example.com
export LLM_ENGINE_API_KEY=my-key
```

---

## Architecture

```
llm-engine CLI
      │
      ▼
  cli/main.py (Typer app)
      │
      ├── cli/commands/auth.py
      ├── cli/commands/chat.py
      ├── cli/commands/models.py
      ├── cli/commands/providers.py
      ├── cli/commands/plugins.py
      ├── cli/commands/routing.py
      ├── cli/commands/tracing.py
      ├── cli/commands/deploy.py
      ├── cli/commands/doctor.py
      ├── cli/commands/config.py
      ├── cli/commands/version.py
      └── cli/commands/sdk.py
      │
      ▼
  cli/utils.py (SDK client factory)
      │
      ▼
  sdk/python/llm_engine/client.py (Python SDK)
      │
      ▼
  LLM Inference Engine Gateway (REST API)
```

The CLI is a thin, authenticated layer over the Python SDK. The SDK handles all HTTP communication, retries, serialization, and authentication. The CLI handles formatting output, managing profiles, and providing a user-friendly interface.
