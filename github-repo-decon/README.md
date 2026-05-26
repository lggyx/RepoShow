# GitHub 仓库解构提取技能 (GitHub Repo Decon)

> 对 GitHub 开源仓库进行结构化分析，快速提取项目结构、技术栈、核心文件和架构信息。

## 核心特性

- 🔍 自动解析 GitHub 仓库 URL（支持多种格式）
- 📊 结构化分析报告（Markdown/JSON）
- 🏗️ 技术栈自动识别
- 📁 目录结构可视化（带图标分类）
- ⚙️ 配置文件智能识别
- 📦 依赖分析
- 🧩 架构洞察
- 🎯 支持深度分析和聚焦模式

## 快速开始

### 1. 环境变量配置

**方式一：使用 .env 文件（推荐）**

在 skill 目录下创建 `.env` 文件（可参考 `.env.example`）：

```bash
GITHUB_TOKEN="your-github-token-here"
```

脚本会自动加载 `.env` 文件，无需手动 export。

**方式二：手动设置环境变量**

```bash
export GITHUB_TOKEN="your-github-token-here"
```

获取 Token：
1. 访问 https://github.com/settings/tokens
2. 生成新的 Personal Access Token
3. 勾选 `repo` 或 `public_repo` 权限

### 2. 基础分析

```bash
python3 scripts/main.py analyze https://github.com/owner/repo
```

### 3. 指定分支分析

```bash
python3 scripts/main.py analyze https://github.com/owner/repo --branch develop
```

### 4. 深度分析

```bash
python3 scripts/main.py analyze https://github.com/owner/repo --deep
```

### 5. 保存报告到文件

```bash
python3 scripts/main.py analyze https://github.com/owner/repo --output report.md
python3 scripts/main.py analyze https://github.com/owner/repo --deep --output deep_report.md
```

## 支持的 URL 格式

- 完整 URL：`https://github.com/owner/repo`
- 带分支：`https://github.com/owner/repo/tree/develop`
- 简写：`owner/repo`

## 分析维度

### 基础分析（默认）

- 📋 仓库基本信息（Stars、Forks、License、语言）
- 📖 README 摘要
- 📁 目录结构（树形展示）
- ⚙️ 配置文件识别
- 📝 核心代码文件识别
- 🏗️ 技术栈推断
- 🧩 架构洞察

### 深度分析（`--deep`）

- 📊 语言分布百分比
- 📚 完整文档列表
- 🗂️ 数据文件识别
- 🏗️ 详细架构分析

## 子命令

### `analyze` - 分析仓库

```bash
python3 scripts/main.py analyze <repo_url> [options]
```

**选项：**
- `--branch`：指定分支（默认自动检测 main/master）
- `--deep`：深度分析模式
- `--focus`：重点分析领域（all/code/config/docs）
- `--output`：输出文件路径（默认 stdout）
- `--max-files`：最大分析文件数（默认 50）
- `--json`：JSON 格式输出

### `list-files` - 列出仓库文件

```bash
python3 scripts/main.py list-files <repo_url> [--path <子目录>]
```

### `read-file` - 读取指定文件内容

```bash
python3 scripts/main.py read-file <repo_url> --path <文件路径> [--output <输出文件>]
```

### `auth-check` - 检查环境变量

```bash
python3 scripts/main.py auth-check
```

## 典型触发话术

- "帮我分析一下这个 GitHub 仓库：https://github.com/owner/repo"
- "看看这个开源项目的结构"
- "这个项目用到了什么技术栈？"
- "帮我总结一下这个仓库的核心功能"
- "分析一下这个项目的架构"
- "列出这个仓库的所有配置文件"
- "看看这个项目的 README 讲了什么"

## 文件分类图标

- 📁 目录
- 📄 普通文件
- ⚙️ 配置文件
- 📝 代码文件
- 📖 README 文档

## 识别规则

### 配置文件
- 扩展名：`.json`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.conf`, `.xml`, `.gradle`, `.pom`, `.lock`, `.env.example`
- 特定文件名：`package.json`, `requirements.txt`, `Dockerfile`, `Makefile`, `.gitignore`, `LICENSE` 等

### 代码文件
- 扩展名：`.py`, `.js`, `.ts`, `.tsx`, `.jsx`, `.java`, `.kt`, `.go`, `.rs`, `.c`, `.cpp`, `.rb`, `.php`, `.swift` 等

### 跳过目录
- `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`, `dist`, `build`, `.idea`, `.vscode`

## 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `GITHUB_TOKEN` | 是 | GitHub Personal Access Token |

## API 限制

- 认证后：5000 次/小时
- 建议使用 `--max-files` 控制分析范围
- 大型仓库建议使用 `--focus` 聚焦分析

## 参考文档

- [API 详细说明](references/API_REFERENCE.md)
- [快速查询命令](references/CHEATSHEET.md)

## License

Apache-2.0
