# RepoShow Instructions

## Project

Transform GitHub repositories into PPT presentations.

Skills: env-manager, github-repo-decon, raccoon-ppt

## Setup

```bash
# Clone with submodules
git clone --recursive https://github.com/your-org/RepoShow.git
cd RepoShow

# If already cloned without submodules:
git submodule update --init --recursive

# If no Python, install uv first:
# powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/install-uv.ps1 | Invoke-Expression"

# Initialize environment
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
uv run python3 env-manager/scripts/main.py check
```

## Environment

Auto-loads `.env` from project root.

Required:
- GITHUB_TOKEN (optional but recommended)
- RACCOON_API_TOKEN (required)

## Workflow

1. User sends GitHub URL
2. Analyze: `uv run python3 github-repo-decon/scripts/main.py analyze <url>`
3. Ask style preferences
4. Generate: `uv run python3 raccoon-ppt-skill/scripts/main.py generate --prompt "..." --role "..." --scene "..." --audience "..."`
5. Open downloaded .pptx

## Env Vars

- GITHUB_TOKEN (optional but recommended)
- RACCOON_API_TOKEN (required)
- RACCOON_API_HOST (optional)

Auto-loaded from `.env`.
