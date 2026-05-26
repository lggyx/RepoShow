# RepoShow

Transform GitHub repositories into PPT presentations.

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
python3 env-manager/scripts/main.py init
python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
python3 env-manager/scripts/main.py check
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
