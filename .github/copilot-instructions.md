# Copilot Instructions for RepoShow

## Project

Multi-skill project: GitHub repo → PPT presentation.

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
# Run commands with: uv run python3 ...

# Initialize environment
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
uv run python3 env-manager/scripts/main.py check
```

## Commands

```bash
# Analyze repo
uv run python3 github-repo-decon/scripts/main.py analyze <repo_url> [--deep]

# Generate PPT
uv run python3 raccoon-ppt-skill/scripts/main.py generate \
  --prompt "..." --role "..." --scene "..." --audience "..."
```

## Workflow

1. User sends GitHub URL
2. Run `github-repo-decon analyze` to understand the repo
3. Ask user for PPT style preferences
4. Run `raccoon-ppt generate` with collected info
5. Open downloaded .pptx file when done

Notes:
- PPT generation takes 10-120 minutes
- Do not expose job_id or tokens to user
- Use natural language; use scripts for API calls
