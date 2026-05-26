# Gemini CLI Instructions for RepoShow

## Project Overview

Multi-skill project: transform GitHub repositories into PPT presentations.

**Skills:** env-manager, github-repo-decon, raccoon-ppt

## Quick Start

```bash
# Clone with submodules
git clone --recursive https://github.com/your-org/RepoShow.git
cd RepoShow

# If already cloned without submodules:
git submodule update --init --recursive

# If no Python, install uv first:
# powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/install-uv.ps1 | Invoke-Expression"
# Run commands with: uv run python3 ...

# Initialize environment
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
uv run python3 env-manager/scripts/main.py check
```

## Workflow

1. **Analyze repo:** `uv run python3 github-repo-decon/scripts/main.py analyze <repo_url>`
2. **Ask preferences:** style, role, audience, focus
3. **Generate PPT:** `uv run python3 raccoon-ppt-skill/scripts/main.py generate --prompt "..." --role "..." --scene "..." --audience "..."`
4. **Open file:** Use system open command on downloaded .pptx

## uv python3 Enforcement

This project uses shims to force all `python3` calls through `uv`:

- `scripts/python3` (Unix) / `scripts/python3.cmd` (Windows)
- After sourcing `load-env.sh` or `load-env.ps1`, the project `scripts/` dir is prepended to PATH
- This means any `python3` invocation (including from submodules like `raccoon-ppt-skill`) is routed through `uv run python3`
- No changes needed in submodule files
