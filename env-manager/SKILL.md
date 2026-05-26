---
name: env-manager
description: >
  Central environment variable manager for the project. Loads, validates, and
  injects API keys and credentials used by other skills. Run this skill first
  before using other skills to ensure all required environment variables are
  properly set. Keywords: env, environment, api-key, token, credential,
  环境变量, 配置, .env, 密钥.
metadata:
  {
    "clawdbot":
      {
        "emoji": "🔧",
        "requires":
          {
            "bins": ["python3"],
          },
      },
  }
---

# Environment Manager Skill

集中管理项目中所有 skill 所需的环境变量。在使用其他 skill（如 `raccoon-ppt`、`github-repo-decon`）之前，先运行本 skill 确保环境变量已正确加载。

## 快速判断：何时使用本 Skill

**立即使用（第一优先）：**
- 用户首次使用项目中的任何 skill
- 用户报告"API 错误"、"Token 无效"、"未设置环境变量"
- 新 clone 项目后初始化环境
- 用户要求"配置环境变量"、"设置 API Key"

**次要使用：**
- 切换 GitHub Token 或小浣熊 Token
- 检查当前环境变量状态
- 批量配置多个 skill 的凭证

**不要使用：**
- 用户只是询问某个环境变量的含义（给说明即可）
- 用户已经在其他 skill 中成功配置过环境

## 核心规则（必读）

**交互原则：**
1. 集中管理所有 API Key，避免每个 skill 单独配置
2. 支持 `.env` 文件和 shell 注入两种方式
3. 校验 Token 格式和有效性
4. 用自然语言交互，不暴露敏感信息

**环境变量规范：**
5. 集中存放在项目根目录 `.env` 文件
6. 每个 skill 的脚本会自动向上查找 `.env` 文件
7. Shell 环境下使用 `source` 命令加载

**支持的变量：**
8. `GITHUB_TOKEN` - GitHub API Token（github-repo-decon 需要）
9. `RACCOON_API_TOKEN` - 小浣熊 PPT API Token（raccoon-ppt 需要）
10. `RACCOON_API_HOST` - 小浣熊 API 地址（可选，默认 https://xiaohuanxiong.com）

## 环境变量配置

**方式一：使用 .env 文件（推荐）**

在项目根目录创建 `.env` 文件：

```bash
# 项目根目录 .env
GITHUB_TOKEN="ghp_xxxxxxxxxxxx"
RACCOON_API_TOKEN="your-raccoon-token"
RACCOON_API_HOST="https://xiaohuanxiong.com"
```

各 skill 的脚本会自动从 `scripts/` 向上查找到根目录的 `.env`。

**方式二：Shell 注入**

对于非 Python 场景，使用 source 命令加载：

```bash
# Bash/Zsh
source scripts/shell.sh

# PowerShell
. scripts/shell.ps1
```

## 标准工作流

### 步骤 1：初始化环境

```bash
cd ~/.openclaw/skills/env-manager
python3 scripts/main.py init
```

这会创建 `.env` 模板文件（如果不存在）。

### 步骤 2：配置环境变量

```bash
# 编辑 .env 文件填入实际值
# 或使用交互式命令
python3 scripts/main.py set GITHUB_TOKEN "ghp_xxxxxxxxxxxx"
python3 scripts/main.py set RACCOON_API_TOKEN "your-token"
```

### 步骤 3：校验环境

```bash
python3 scripts/main.py check
```

输出示例：
```
🔧 环境变量检查结果：

✅ GITHUB_TOKEN       已设置 (40字符)
✅ RACCOON_API_TOKEN  已设置 (32字符)
⚠️  RACCOON_API_HOST  未设置（将使用默认值 https://xiaohuanxiong.com）

所有必需的 environment variables 已就绪。
```

### 步骤 4：在其他 skill 中使用

**Python 脚本（自动加载）：**
```bash
# 无需额外操作，脚本会自动加载 .env
python3 scripts/main.py auth-check
python3 scripts/main.py analyze https://github.com/owner/repo
```

**Shell 命令（需 source）：**
```bash
# 先加载环境变量到当前 shell
source scripts/shell.sh

# 然后执行命令
python3 scripts/main.py auth-check
```

## 子命令

### `init` - 初始化 .env 文件
```bash
python3 scripts/main.py init [--force]
```
- `--force`: 覆盖已存在的 `.env` 文件

### `set` - 设置单个环境变量
```bash
python3 scripts/main.py set <KEY> <VALUE>
```

### `check` - 检查环境变量状态
```bash
python3 scripts/main.py check
```

### `source` - 输出 shell source 命令
```bash
# Bash/Zsh
python3 scripts/main.py source

# PowerShell
python3 scripts/main.py source --shell powershell
```

### `validate` - 验证 Token 格式
```bash
python3 scripts/main.py validate GITHUB_TOKEN
python3 scripts/main.py validate RACCOON_API_TOKEN
```

## Shell 集成

### Bash/Zsh（~/.bashrc 或 ~/.zshrc）

```bash
# 自动加载项目环境变量
export PROJECT_ROOT="$HOME/.openclaw/skills"
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a
    source "$PROJECT_ROOT/.env"
    set +a
fi
```

### PowerShell（$PROFILE）

```powershell
$envPath = "$HOME\.openclaw\skills\.env"
if (Test-Path $envPath) {
    Get-Content $envPath | ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') {
            [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
        }
    }
}
```

## 推荐的 OpenClaw 触发话术

- "帮我配置一下环境变量"
- "设置 GitHub Token"
- "初始化项目环境"
- "检查一下环境变量有没有配好"
- "配置小浣熊 PPT 的 API Token"

## 注意事项

**不要做：**
- 不要将 `.env` 文件提交到 Git
- 不要暴露完整的 Token 值给用户
- 不要在日志中打印敏感信息

**要做：**
- 使用 `.env.example` 作为模板
- 提供清晰的错误提示
- 支持多种 shell 环境
- 自动向上查找 `.env` 文件

## 参考文档

- [Shell 脚本说明](references/SHELL_HELPERS.md)
- [快速参考](references/CHEATSHEET.md)
