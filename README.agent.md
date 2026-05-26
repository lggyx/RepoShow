# RepoShow - Agent Instructions

## Project Overview

Multi-skill project that transforms GitHub repositories into PPT presentations.

**Skills:**
- `env-manager` - Central environment variable management
- `github-repo-decon` - GitHub repository analysis and deconstruction
- `raccoon-ppt` - PPT generation via 小浣熊 OpenAPI

## Directory Structure

```
RepoShow/
├── .env.example          # Environment variable template
├── .gitignore
├── README.md             # Human-readable documentation
├── AGENTS.md             # Kilo/OpenClaw agent instructions
├── CLAUDE.md             # Claude Code agent instructions
├── scripts/
│   ├── load-env.sh       # Bash/Zsh env loader
│   └── load-env.ps1      # PowerShell env loader
├── env-manager/
│   ├── SKILL.md
│   └── scripts/main.py
├── github-repo-decon/
│   ├── SKILL.md
│   └── scripts/main.py
└── raccoon-ppt-skill/
    ├── SKILL.md
    └── scripts/main.py
```

## Environment Variables

| Variable | Required | Used By | Default |
|----------|----------|---------|---------|
| `GITHUB_TOKEN` | Optional (recommended) | github-repo-decon | - |
| `RACCOON_API_TOKEN` | Yes | raccoon-ppt | - |
| `RACCOON_API_HOST` | No | raccoon-ppt | https://xiaohuanxiong.com |

## uv python3 Enforcement

This project uses shims to force all `python3` calls through `uv`:

- `scripts/python3` (Unix) / `scripts/python3.cmd` (Windows) / `scripts/python3.ps1` (PowerShell)
- After sourcing `load-env.sh` or `load-env.ps1`, the project `scripts/` dir is prepended to PATH
- This means any `python3` invocation (including from submodules like `raccoon-ppt-skill`) is routed through `uv run python3`
- No changes needed in submodule files
- If uv is not installed, the shim prints an error with install instructions

## Quick Start

```bash
# Clone with submodules (recommended)
git clone --recursive https://github.com/your-org/RepoShow.git
cd RepoShow

# If already cloned without submodules:
git submodule update --init --recursive

# Ensure Python is available
python3 --version || uv --version

# If no Python, install uv first:
# powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/install-uv.ps1 | Invoke-Expression"
# Then run commands with: uv run python3 ...

# Initialize environment
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"
uv run python3 env-manager/scripts/main.py check
```

## Agent Workflow

### 1. Environment Setup (First Run)

```bash
# Initialize .env
uv run python3 env-manager/scripts/main.py init

# Set required tokens
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"

# Verify
uv run python3 env-manager/scripts/main.py check
```

### 2. Repository Analysis

When user sends a GitHub repo URL:

```bash
uv run python3 github-repo-decon/scripts/main.py analyze <repo_url> [--deep] [--focus code|config|docs]
```

**Supported URL formats:**
- `https://github.com/owner/repo`
- `https://github.com/owner/repo/tree/branch`
- `owner/repo`

**Output:** Structured Markdown report with:
- Repository info (language, stars, description)
- README summary
- Directory structure
- Config files identified
- Tech stack detection
- Architecture insights

### 3. PPT Generation

After analysis, ask user for preferences:
- Role (研究人员/产品经理/工程师/管理者)
- Scene (技术分享/项目汇报/商业提案/培训教学)
- Audience (公司内部/投资人/技术团队/学生)
- Focus areas (architecture/tech stack/core features)

Then generate PPT:

```bash
uv run python3 raccoon-ppt-skill/scripts/main.py generate \
  --prompt "基于 [repo] 分析结果生成PPT" \
  --role "角色" \
  --scene "场景" \
  --audience "受众" \
  --wait-mode short
```

**Status management:**
- Check status: `uv run python3 raccoon-ppt-skill/scripts/main.py list-jobs`
- Check job: `uv run python3 raccoon-ppt-skill/scripts/main.py check-job --state-path <path>`
- Resume: `uv run python3 raccoon-ppt-skill/scripts/main.py generate --prompt "补充内容" --resume-state <path>`

### 4. Open PPT

After completion, try to open the downloaded PPT file:
- Windows: `start <file.pptx>` or open with PowerPoint/WPS
- macOS: `open <file.pptx>`
- Linux: `xdg-open <file.pptx>`

## Skill Routing

| User Intent | Skill | Command |
|-------------|-------|---------|
| "analyze repo", "查看仓库结构" | github-repo-decon | `analyze <url>` |
| "generate PPT", "生成PPT" | raccoon-ppt | `generate --prompt ...` |
| "configure env", "设置Token" | env-manager | `set <KEY> <VALUE>` |
| "check status", "环境检查" | env-manager | `check` |

## Notes

- Do not expose `job_id`, internal state names, or API tokens to users
- PPT generation takes 10-120 minutes; inform user of estimated time
- Use natural language for user interaction; use scripts for API calls
- `.env` is gitignored; never commit credentials

## Reference Files

- Human docs: `README.md`
- Skill definitions: `<skill>/SKILL.md`
- API reference: `<skill>/references/API_REFERENCE.md`
- Quick commands: `<skill>/references/CHEATSHEET.md`
