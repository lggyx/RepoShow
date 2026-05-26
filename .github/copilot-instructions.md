# Copilot Instructions for RepoShow

## Project

Multi-skill project: GitHub repo → PPT presentation.

Skills: env-manager, github-repo-decon, raccoon-ppt

## Environment

Auto-loads `.env` from project root. Required:

- `GITHUB_TOKEN` - GitHub PAT
- `RACCOON_API_TOKEN` - 小浣熊 PPT API

## Commands

```bash
# Setup
python3 env-manager/scripts/main.py init
python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
python3 env-manager/scripts/main.py check

# Analyze repo
python3 github-repo-decon/scripts/main.py analyze https://github.com/owner/repo

# Generate PPT
python3 raccoon-ppt-skill/scripts/main.py generate \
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
