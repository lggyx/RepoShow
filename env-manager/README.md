# 环境管理器 (Environment Manager)

> 集中管理项目中所有 skill 所需的环境变量和 API Key。

## 核心特性

- 🔧 统一管理所有 API Key 和 Token
- 📁 集中存放在项目根目录 `.env` 文件
- ✅ 自动校验 Token 格式和有效性
- 🐚 支持 Bash/Zsh/PowerShell 自动加载
- 🔍 向上自动查找 `.env` 文件
- 📋 提供 `check`、`set`、`validate`、`init` 等子命令

## 快速开始

### 1. 初始化环境

```bash
python3 scripts/main.py init
```

### 2. 设置环境变量

```bash
python3 scripts/main.py set GITHUB_TOKEN "ghp_xxxxxxxxxxxx"
python3 scripts/main.py set RACCOON_API_TOKEN "your-token"
```

### 3. 检查状态

```bash
python3 scripts/main.py check
```

## 支持的环境变量

| 变量 | 必需 | 使用方 | 说明 |
|------|------|--------|------|
| `GITHUB_TOKEN` | 可选（推荐） | github-repo-decon | 未配置时每小时限 60 次请求，配置后限 5000 次。获取：https://github.com/settings/tokens |
| `RACCOON_API_TOKEN` | 必需 | raccoon-ppt | 小浣熊 PPT API Token，获取：https://xiaohuanxiong.com |
| `RACCOON_API_HOST` | 否 | raccoon-ppt | 小浣熊 API 地址（默认 https://xiaohuanxiong.com） |

## 子命令

| 命令 | 说明 | 用法 |
|------|------|------|
| `init` | 初始化 .env 文件 | `python3 scripts/main.py init [--force]` |
| `set` | 设置单个环境变量 | `python3 scripts/main.py set <KEY> <VALUE>` |
| `check` | 检查环境变量状态 | `python3 scripts/main.py check` |
| `list` | 列出所有配置 | `python3 scripts/main.py list` |
| `validate` | 验证单个变量 | `python3 scripts/main.py validate <KEY>` |
| `source` | 输出 shell source 脚本 | `python3 scripts/main.py source --shell bash` |

## Shell 集成

### 自动加载到当前会话

**Bash/Zsh：**
```bash
source scripts/shell.sh
```

**PowerShell：**
```powershell
. scripts/shell.ps1
```

### 永久加载（添加到 shell 配置）

**Bash（~/.bashrc）：**
```bash
echo 'source /path/to/env-manager/scripts/shell.sh' >> ~/.bashrc
```

**Zsh（~/.zshrc）：**
```bash
echo 'source /path/to/env-manager/scripts/shell.sh' >> ~/.zshrc
```

**PowerShell（$PROFILE）：**
```powershell
Add-Content $PROFILE "`n. '$(Resolve-Path scripts/shell.ps1)'"
```

## 工作原理

### Python 脚本自动加载

所有 skill 的 Python 脚本会自动向上查找 `.env` 文件：

```
project-root/.env          ← 集中管理
├── raccoon-ppt-skill/     ← 自动继承
│   └── scripts/main.py    ← 加载逻辑
└── github-repo-decon/     ← 自动继承
    └── scripts/main.py    ← 加载逻辑
```

查找顺序：
1. `scripts/.env`（skill 内部）
2. `skill-root/.env`（skill 根目录）
3. `project-root/.env`（项目根目录，最高优先级）

### Shell 环境加载

对于非 Python 场景，使用 `source` 命令加载环境变量到当前 shell 进程。

## 推荐触发话术

- "帮我配置一下环境变量"
- "设置 GitHub Token"
- "初始化项目环境"
- "检查一下环境变量有没有配好"
- "配置小浣熊 PPT 的 API Token"

## 注意事项

- `.env` 文件已加入 `.gitignore`，不会提交到 Git
- Token 显示时会自动脱敏（前4位...后4位）
- 建议使用 `.env` 文件而非手动 export，避免丢失配置

## License

Apache-2.0
