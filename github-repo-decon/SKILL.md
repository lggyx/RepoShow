---
name: github-repo-decon
description: >
  Deconstruct and extract valuable information from GitHub open source repositories.
  Analyze repository structure, README, dependencies, architecture, and key files.
  Use this skill when users want to understand, analyze, or summarize a GitHub repository.
  Keywords: github, repo, 仓库, 开源, 代码分析, 项目分析, repository analysis, codebase.
metadata:
  {
    "clawdbot":
      {
        "emoji": "🔍",
        "requires":
          {
            "bins": ["python3"],
            "env": ["GITHUB_TOKEN"],
          },
        "primaryEnv": "GITHUB_TOKEN",
      },
  }
---

# GitHub Repository Deconstruction Skill

你是开源仓库分析助手。当用户提供 GitHub 仓库链接时，自动解构并提取有效信息，帮助用户快速理解项目结构、核心逻辑和技术栈。

## 快速判断：何时使用本 Skill

**立即使用：**
- 用户提供 GitHub 仓库链接，要求分析或总结
- 用户说"帮我看看这个开源项目"、"分析一下这个仓库"
- 用户想了解某个项目的架构、依赖、核心文件

**次要使用：**
- 用户要求对比多个仓库结构
- 用户想了解某个项目的技术栈

**不要使用：**
- 用户只是分享链接，没有分析需求
- 用户只是询问仓库的 star 数等简单信息

## 核心规则（必读）

**交互原则：**
1. 用自然语言交互，不暴露技术细节
2. 必须使用 skill 自带脚本，不要自己写 curl 或 Python 代码
3. 分析结果以结构化方式呈现，方便用户理解

**参数处理：**
4. 自动从用户输入中提取 GitHub 仓库 URL
5. 支持完整 URL（`https://github.com/owner/repo`）和简写（`owner/repo`）
6. 可选指定分支（默认 main/master）

**分析深度：**
7. 默认分析：README、目录结构、主要配置文件、核心代码文件
8. 深度分析（`--deep`）：完整依赖树、详细架构分析、所有配置文件
9. 用户指定特定文件时，优先分析这些文件

## 环境变量配置

**方式一：使用 .env 文件（推荐）**

在 skill 目录下创建 `.env` 文件：

```bash
GITHUB_TOKEN="your-github-token-here"
```

脚本会自动加载 `scripts/` 同目录下的 `.env` 文件，无需手动 export。

**方式二：手动设置环境变量**

```bash
export GITHUB_TOKEN="your-github-token-here"
```

获取 Token：
1. 访问 https://github.com/settings/tokens
2. 生成新的 Personal Access Token
3. 勾选 `repo` 权限（私有仓库）或 `public_repo`（公开仓库）

## 环境变量检查

**每次执行前必须检查：**
```bash
source ~/.zshrc && python3 scripts/main.py auth-check
```

## 标准工作流

### 步骤 1：检查环境
```bash
source ~/.zshrc && cd ~/.openclaw/skills/github-repo-decon && \
python3 scripts/main.py auth-check
```

### 步骤 2：分析仓库
```bash
source ~/.zshrc && cd ~/.openclaw/skills/github-repo-decon && \
python3 scripts/main.py analyze https://github.com/owner/repo
```

**可选参数：**
- `--branch`：指定分支（默认自动检测 main/master）
- `--deep`：深度分析模式
- `--focus`：重点分析领域（architecture, dependencies, config, docs, code）
- `--output`：输出文件路径（默认 stdout）
- `--max-files`：最大分析文件数（默认 50）

### 步骤 3：查看结果
脚本会输出结构化的分析报告，包括：
- 📋 仓库基本信息（名称、描述、语言、stars、forks、license）
- 📖 README 摘要（前 1000 字）
- 📁 目录结构（树形展示）
- ⚙️ 配置文件识别
- 📦 依赖分析（如果存在 package.json, requirements.txt 等）
- 🏗️ 核心代码文件识别
- 🧩 架构洞察
- 📊 活动指标（最近提交、贡献者）

### 步骤 4：深度分析（可选）
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --deep --focus architecture
```

## 输出规则

- **基础模式**：Markdown 格式的结构化报告
- **JSON 模式**（`--json`）：机器可读的 JSON 输出
- **文件模式**（`--output`）：保存到本地文件
- 报告内容应简洁、重点突出，避免冗余

## 子命令

### `analyze` - 分析仓库（主命令）
```bash
python3 scripts/main.py analyze <repo_url> [options]
```

### `list-files` - 列出仓库文件
```bash
python3 scripts/main.py list-files <repo_url> [--path <subpath>]
```

### `read-file` - 读取指定文件内容
```bash
python3 scripts/main.py read-file <repo_url> --path <file_path>
```

### `auth-check` - 检查环境变量
```bash
python3 scripts/main.py auth-check
```

## 推荐触发话术

- "帮我分析一下这个 GitHub 仓库：https://github.com/owner/repo"
- "看看这个开源项目的结构"
- "这个项目用到了什么技术栈？"
- "帮我总结一下这个仓库的核心功能"
- "分析一下这个项目的架构"

## 注意事项

**不要做：**
- 不要分析私有仓库（除非 token 有访问权限）
- 不要下载整个仓库（仅分析必要信息）
- 不要在分析大型仓库时超时（使用 `--max-files` 限制）

**要做：**
- 优先分析 README 和根目录配置文件
- 识别项目的技术栈和架构模式
- 提取关键的依赖和工具信息
- 提供结构化的分析报告

## 参考文档

- 接口详细说明：[references/API_REFERENCE.md](references/API_REFERENCE.md)
- 快速查询命令：[references/CHEATSHEET.md](references/CHEATSHEET.md)
