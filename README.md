# RepoShow

> 将任意 GitHub 开源仓库快速转化为 PPT 演示文稿。

## 使用流程

```
配置环境 → 发送仓库链接 → 自动分析 → 选择风格 → 生成 PPT → 自动打开
```

### 1. 配置环境

首次使用时需要配置 API Token。

**方式一：通过 env-manager（推荐）**

```bash
cd RepoShow
uv run python3 env-manager/scripts/main.py init
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "你的GitHub Token"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "你的小浣熊Token"
uv run python3 env-manager/scripts/main.py check
```

**方式二：直接编辑 `.env` 文件**

在项目根目录创建 `.env`：

```env
GITHUB_TOKEN="你的GitHub Token"
RACCOON_API_TOKEN="你的小浣熊Token"
RACCOON_API_HOST="https://xiaohuanxiong.com"
```

#### Token 说明

| Token | 必需 | 说明 | 获取方式 |
|-------|------|------|----------|
| `GITHUB_TOKEN` | **可选（推荐）** | GitHub API 访问令牌。未配置时每小时限 60 次请求，配置后限 5000 次 | [GitHub Settings → Tokens](https://github.com/settings/tokens) |
| `RACCOON_API_TOKEN` | **必需** | 小浣熊 PPT 生成 API Token，不配置则无法生成 PPT | [小浣熊平台](https://xiaohuanxiong.com) |

**注意：** 如果只是使用 `github-repo-decon` 分析公开仓库，可以暂不配置 `GITHUB_TOKEN`，但遇到速率限制（每小时 60 次）后需要配置。

### 2. 发送仓库链接

直接将任意 GitHub 仓库链接发送给 Agent：

```
https://github.com/owner/repo
```

或简写：

```
owner/repo
```

Agent 会自动识别并启动分析流程。

### 3. Agent 自动处理

Agent 会依次执行：

1. **解构仓库** — 分析项目结构、技术栈、核心文件、README、依赖配置
2. **提取有效信息** — 生成结构化分析报告
3. **询问风格偏好** — 选择演示风格、页数、重点方向

### 4. 选择风格与细节调整

Agent 会展示风格选项供你选择：

- **演示风格**：技术分享 / 项目汇报 / 商业提案 / 培训教学
- **讲述者身份**：研究人员 / 产品经理 / 工程师 / 管理者
- **目标受众**：公司内部 / 投资人 / 技术团队 / 学生
- **重点方向**：架构设计 / 技术栈 / 核心功能 / 应用场景

你可以随时补充或调整，例如：

```
重点突出微服务架构部分
面向非技术人员，减少技术术语
增加应用场景和落地案例
```

### 5. 生成 PPT 并自动打开

确认风格后，Agent 调用小浣熊 PPT API 生成演示文稿。

**预计时间**：10-120 分钟（取决于任务队列情况）

**完成后**：Agent 会自动检测电脑上的 PPT 打开工具（如 PowerPoint、WPS 等），并尝试直接打开文件。

```bash
# 查看任务进度
uv run python3 raccoon-ppt-skill/scripts/main.py list-jobs

# 查询单个任务
uv run python3 raccoon-ppt-skill/scripts/main.py check-job --state-path ./output/jobs/job_xxx.json
```

## 项目结构

```
RepoShow/
├── .env.example              # 环境变量模板
├── .gitignore
├── README.md                 # 本文件（给人看的）
├── README.agent.md           # Agent 专用文档
├── AGENTS.md                 # Kilo/OpenClaw agent 指令
├── CLAUDE.md                 # Claude Code agent 指令
├── GEMINI.md                 # Gemini CLI agent 指令
├── scripts/
│   ├── load-env.sh           # Bash/Zsh 环境加载器
│   ├── load-env.ps1          # PowerShell 环境加载器
│   ├── python3               # uv python3 shim (Unix)
│   ├── python3.cmd           # uv python3 shim (Windows CMD)
│   └── python3.ps1           # uv python3 shim (PowerShell)
├── env-manager/              # 环境变量管理
│   ├── SKILL.md
│   └── scripts/main.py
├── github-repo-decon/        # GitHub 仓库解构
│   ├── SKILL.md
│   └── scripts/main.py
└── raccoon-ppt-skill/        # PPT 生成
    ├── SKILL.md
    └── scripts/main.py
```

## 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `GITHUB_TOKEN` | 可选（推荐） | GitHub Personal Access Token |
| `RACCOON_API_TOKEN` | 必需 | 小浣熊 PPT API Token |
| `RACCOON_API_HOST` | 否 | 小浣熊 API 地址（默认 https://xiaohuanxiong.com） |

## uv python3 强制路由机制

本项目在 `scripts/` 目录下放置了 `python3` shim 文件（Unix `python3`、Windows `python3.cmd`、PowerShell `python3.ps1`）。

**工作原理：**
1. 执行 `source scripts/load-env.sh`（Bash）或 `. scripts/load-env.ps1`（PowerShell）后，项目 `scripts/` 目录会被加入 `PATH` 最前面
2. 此后所有 `python3` 命令（包括 `raccoon-ppt-skill` 等子仓库内部的调用）都会优先命中本项目 shim
3. shim 内部调用 `uv run python3 ...`，强制使用 uv 管理 Python 运行时
4. 如果未安装 uv，shim 会输出安装指引并报错退出

**效果：**
- 无需修改 `raccoon-ppt-skill` 等子仓库代码
- 全局统一使用 uv 管理 Python
- 子仓库内的 `python3` 调用自动走 uv

## 快速开始

```bash
# 1. 克隆项目（包含子仓库）
git clone --recursive https://github.com/your-org/RepoShow.git
cd RepoShow

# 如果已经克隆但缺少子仓库，运行：
git submodule update --init --recursive

# 2. 确保有 Python 运行环境
# 本项目使用 uv 管理 Python，如未安装会自动提示安装
uv run python3 --version   # 或 uv --version

# 3. 初始化环境
uv run python3 env-manager/scripts/main.py init

# 4. 设置 Token
uv run python3 env-manager/scripts/main.py set GITHUB_TOKEN "ghp_xxx"
uv run python3 env-manager/scripts/main.py set RACCOON_API_TOKEN "xxx"

# 5. 验证环境
uv run python3 env-manager/scripts/main.py check

# 6. 将仓库链接发送给 Agent 即可
```

### 关于 Python 运行环境

本项目的 Python 脚本依赖 `python3` 命令。如果你的环境中没有 Python：

**方式一：使用 uv（推荐）**

```bash
# 安装 uv（一键脚本）
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/install-uv.ps1 | Invoke-Expression"
# 或
curl -LsSf https://astral.sh/install-uv.sh | sh

# 使用 uv 运行脚本
uv run python3 env-manager/scripts/main.py init
uv run python3 github-repo-decon/scripts/main.py analyze https://github.com/owner/repo
uv run python3 raccoon-ppt-skill/scripts/main.py generate --prompt "..." --role "..." --scene "..." --audience "..."
```

**方式二：直接安装 Python**

从 [python.org](https://www.python.org/downloads/) 下载安装，确保 `python3` 命令可用。

## 典型使用示例

```
用户：https://github.com/facebook/react

Agent：正在分析 facebook/react ...
        ✅ 获取仓库信息
        ✅ 解析 README
        ✅ 分析目录结构
        ✅ 识别技术栈：JavaScript / TypeScript / React

        请选择演示风格：
        A. 技术分享 — 面向开发者，突出架构设计
        B. 项目汇报 — 面向管理层，突出核心价值
        C. 商业提案 — 面向投资人，突出商业潜力
        D. 培训教学 — 面向学生，突出基础概念

用户：选 A，重点讲 Fiber 架构和 Hooks 设计

Agent：好的，已确认风格：技术分享
       重点方向：Fiber 架构、Hooks 设计
       正在生成 PPT...

       📋 任务已创建，预计 10-120 分钟完成
       任务 ID：job_xxxxxx

[30分钟后]

Agent：✅ PPT 生成完成！
       正在打开文件...
       📂 已打开：C:\Users\xxx\output\React架构分析.pptx
```

## 支持的 Agent

本项目支持所有主流 AI Agent：

| Agent | 配置文件 | 说明 |
|-------|----------|------|
| **Kilo / OpenClaw** | `AGENTS.md` | Kilo 专用指令 |
| **Claude Code** | `CLAUDE.md` | Anthropic Claude 专用 |
| **Gemini CLI** | `GEMINI.md` | Google Gemini 专用 |
| **GitHub Copilot** | `.github/copilot-instructions.md` | GitHub Copilot Chat |
| **Cursor** | `.cursor/rules/` | Cursor IDE 内置 Agent |
| **Windsurf** | `.windsurf/rules/` | Windsurf IDE Agent |
| **Cline** | `.cline/rules/` | VSCode Cline 插件 |
| **OpenCode** | `.opencode/AGENTS.md` | OpenCode Agent |
| **Aider** | `.aider.instructions.md` | Aider 编码助手 |
| **Continue** | `.continue/config.json` | Continue.dev 插件 |

所有 Agent 共享相同的项目上下文和 skill 结构，进入项目目录即可自动识别。

## 注意事项

- `.env` 文件已加入 `.gitignore`，不会提交到 Git
- Token 显示时会自动脱敏（前4位...后4位）
- PPT 生成任务通常需要 10-120 分钟，请耐心等待
- 如果任务队列繁忙，Agent 会提示稍后查看进度

## 支持的 Agent

本项目支持所有主流 AI Agent，进入项目目录即可自动识别：

| Agent | 配置文件 | 说明 |
|-------|----------|------|
| **Kilo / OpenClaw** | `AGENTS.md` | Kilo 专用指令 |
| **Claude Code** | `CLAUDE.md` | Anthropic Claude 专用 |
| **Gemini CLI** | `GEMINI.md` | Google Gemini 专用 |
| **OpenCode** | `.opencode/AGENTS.md` | OpenCode Agent |
| **GitHub Copilot** | `.github/copilot-instructions.md` | GitHub Copilot Chat |
| **Cursor** | `.cursor/rules/reposhow.mdc` | Cursor IDE 内置 Agent |
| **Windsurf** | `.windsurf/rules/reposhow.md` | Windsurf IDE Agent |
| **Continue** | `.continue/config.json` | Continue.dev 插件 |
| **Aider** | `.aider.instructions.md` | Aider 编码助手 |

所有 Agent 共享相同的项目上下文和 skill 结构，进入项目目录即可自动识别。

## License

Apache-2.0
