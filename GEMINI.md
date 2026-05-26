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
python3 env-manager/scripts/main.py init
python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
python3 env-manager/scripts/main.py check
```

## Agent Workflow

1. **Analyze repo:** `python3 github-repo-decon/scripts/main.py analyze <repo_url>`
2. **Ask preferences:** style, role, audience, focus
3. **Generate PPT:** `python3 raccoon-ppt-skill/scripts/main.py generate --prompt "..." --role "..." --scene "..." --audience "..."`
4. **Open file:** Use system open command on downloaded .pptx

## Environment Variables

| Variable | Required | Default |
|----------|----------|---------|
| `GITHUB_TOKEN` | Yes | - |
| `RACCOON_API_TOKEN` | Yes | - |
| `RACCOON_API_HOST` | No | https://xiaohuanxiong.com |

Auto-loaded from `.env` in project root.
