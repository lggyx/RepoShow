# Project Context

## Overview

This is a multi-skill project providing:
- **raccoon-ppt**: PPT generation via 小浣熊 OpenAPI
- **github-repo-decon**: GitHub repository analysis and deconstruction
- **env-manager**: Centralized environment variable management

## Directory Structure

```
C:\Users\15853\Workspace\RepoShow\
├── .env.example          # Environment variable template
├── .gitignore
├── AGENTS.md             # This file - Kilo/OpenClaw agent instructions
├── CLAUDE.md             # Claude Code agent instructions
├── scripts/
│   ├── load-env.sh       # Bash/Zsh env loader
│   └── load-env.ps1      # PowerShell env loader
├── env-manager/
│   ├── SKILL.md
│   ├── scripts/main.py
│   ├── scripts/shell.sh
│   └── scripts/shell.ps1
├── github-repo-decon/
│   ├── SKILL.md
│   └── scripts/main.py
└── raccoon-ppt-skill/
    ├── SKILL.md
    └── scripts/main.py
```

## Environment Setup

### Python Runtime

This project requires Python 3. Scripts use `python3` shebang and stdlib only (urllib, json, argparse, pathlib).

**If Python is not available, install uv first:**

```bash
# Windows PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/install-uv.ps1 | Invoke-Expression"

# macOS/Linux
curl -LsSf https://astral.sh/install-uv.sh | sh
```

Then run commands via `uv run python3 ...` instead of `python3 ...`.

### Automatic Loading

**Python scripts** automatically load `.env` from:
- `scripts/.env` (skill-level)
- `<skill-root>/.env` (parent directory)
- `.env` (project root)

**Shell sessions** should source the loader before using skills:

```bash
# Bash/Zsh
source scripts/load-env.sh

# PowerShell
. scripts/load-env.ps1
```

**Note:** After sourcing, the project's `scripts/` directory is prepended to PATH. This means any `python3` invocation (including from submodules like `raccoon-ppt-skill`) will be routed through `uv run python3` automatically.

### Required Environment Variables

| Variable | Required | Used By | Description |
|----------|----------|---------|-------------|
| `GITHUB_TOKEN` | Yes | github-repo-decon | GitHub Personal Access Token |
| `RACCOON_API_TOKEN` | Yes | raccoon-ppt | 小浣熊 PPT API Token |
| `RACCOON_API_HOST` | No | raccoon-ppt | 小浣熊 API endpoint (default: https://xiaohuanxiong.com) |

## Available Skills

### 1. env-manager

Central environment management.

```bash
python3 scripts/main.py init        # Initialize .env
python3 scripts/main.py set KEY VAL # Set variable
python3 scripts/main.py check       # Check status
python3 scripts/main.py validate KEY # Validate format
python3 scripts/main.py source --shell bash  # Output shell loader
```

### 2. github-repo-decon

Analyze GitHub repositories.

```bash
python3 scripts/main.py analyze https://github.com/owner/repo
python3 scripts/main.py analyze https://github.com/owner/repo --deep
python3 scripts/main.py list-files https://github.com/owner/repo --path src
python3 scripts/main.py read-file https://github.com/owner/repo --path README.md
```

### 3. raccoon-ppt

Generate PPT presentations.

```bash
python3 scripts/main.py generate \
  --prompt "帮我做一份AI Agent培训PPT" \
  --role "培训师" \
  --scene "培训教学" \
  --audience "公司内部"
```

## Conventions

### Python

- All scripts use `python3` shebang
- No external dependencies (stdlib only: urllib, json, argparse, pathlib)
- Environment variables loaded automatically from `.env`
- Error messages go to stderr, results to stdout

### Shell

- Bash/Zsh: `scripts/load-env.sh`
- PowerShell: `scripts/load-env.ps1`
- After sourcing, all skill commands available without extra setup

### Git

- `.env` is gitignored
- `.env.example` contains template
- Work in feature branches, PR to main

## Agent Instructions

When user requests involve:
- **GitHub analysis** → use `github-repo-decon` skill
- **PPT generation** → use `raccoon-ppt` skill
- **Environment setup/check** → use `env-manager` skill
- **New skill development** → follow existing skill structure

Always ensure environment is loaded before running skill commands:
1. For Python: automatic via `.env` auto-loading
2. For Shell: source `scripts/load-env.sh` or `. scripts/load-env.ps1`

## Notes

- This project follows the skill structure of `raccoon-ppt-skill` (SenseTime-Copilot)
- Each skill is self-contained in its own directory
- `env-manager` is the central coordination point for credentials
- For Kilo-specific commands and agents, see `.kilo/` directory
