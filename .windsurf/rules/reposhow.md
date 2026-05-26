# RepoShow

Transform GitHub repositories into PPT presentations.

## Commands

```bash
# Setup environment
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
uv run python3 env-manager/scripts/main.py check

# Analyze repo
uv run python3 github-repo-decon/scripts/main.py analyze <repo_url> [--deep]

# Generate PPT
uv run python3 raccoon-ppt-skill/scripts/main.py generate \
  --prompt "..." --role "..." --scene "..." --audience "..."
```

## Workflow

1. User provides GitHub URL
2. Run github-repo-decon analysis
3. Ask for PPT style preferences (role, scene, audience, focus)
4. Generate PPT via raccoon-ppt
5. Open downloaded .pptx file

## Env Vars

- GITHUB_TOKEN (optional but recommended)
- RACCOON_API_TOKEN (required)
- RACCOON_API_HOST (optional)

Auto-loaded from `.env`.
