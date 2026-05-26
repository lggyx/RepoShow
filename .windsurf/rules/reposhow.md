# RepoShow

Transform GitHub repositories into PPT presentations.

## Commands

```bash
# Setup environment
python3 env-manager/scripts/main.py init
python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
python3 env-manager/scripts/main.py check

# Analyze repo
python3 github-repo-decon/scripts/main.py analyze <repo_url> [--deep]

# Generate PPT
python3 raccoon-ppt-skill/scripts/main.py generate \
  --prompt "..." --role "..." --scene "..." --audience "..."
```

## Workflow

1. User provides GitHub URL
2. Run github-repo-decon analysis
3. Ask for PPT style preferences (role, scene, audience, focus)
4. Generate PPT via raccoon-ppt
5. Open downloaded .pptx file

## Env Vars

- `GITHUB_TOKEN` (required)
- `RACCOON_API_TOKEN` (required)
- `RACCOON_API_HOST` (optional)

Auto-loaded from `.env`.
