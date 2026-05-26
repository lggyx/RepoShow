# GitHub 仓库分析快速参考

## 命令速查

### 环境检查
```bash
python3 scripts/main.py auth-check
```

### 基础分析
```bash
python3 scripts/main.py analyze https://github.com/owner/repo
```

### 指定分支
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --branch develop
```

### 深度分析
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --deep
```

### 聚焦特定领域
```bash
# 只看代码文件
python3 scripts/main.py analyze https://github.com/owner/repo --focus code

# 只看配置文件
python3 scripts/main.py analyze https://github.com/owner/repo --focus config

# 只看文档
python3 scripts/main.py analyze https://github.com/owner/repo --focus docs
```

### 保存报告
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --output report.md
python3 scripts/main.py analyze https://github.com/owner/repo --deep --output deep_report.md
```

### 限制文件数
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --max-files 100
```

### JSON 输出
```bash
python3 scripts/main.py analyze https://github.com/owner/repo --json
```

## 子命令

| 命令 | 说明 | 用法 |
|------|------|------|
| `auth-check` | 检查环境变量 | `python3 scripts/main.py auth-check` |
| `analyze` | 分析仓库 | `python3 scripts/main.py analyze <repo_url> [options]` |
| `list-files` | 列出文件 | `python3 scripts/main.py list-files <repo_url> [--path <子目录>]` |
| `read-file` | 读取文件 | `python3 scripts/main.py read-file <repo_url> --path <文件路径>` |

## URL 格式

支持多种格式：
- 完整 URL：`https://github.com/owner/repo`
- 带分支：`https://github.com/owner/repo/tree/develop`
- 简写：`owner/repo`

## 配置文件名识别

### 语言/包管理
- `package.json`, `requirements.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`
- `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle`, `Gemfile`, `composer.json`
- `Pipfile`, `package-lock.json`, `yarn.lock`

### 构建/部署
- `Dockerfile`, `docker-compose.yml`, `docker-compose.yaml`
- `Makefile`, `CMakeLists.txt`

### 代码质量
- `.eslintrc`, `.prettierrc`, `jest.config.js`, `babel.config.js`
- `pytest.ini`, `tox.ini`, `.coveragerc`

### CI/CD
- `.github/workflows/*.yml`, `.github/workflows/*.yaml`
- `.gitlab-ci.yml`, `.travis.yml`

### 文档
- `README.md`, `README.rst`, `CHANGELOG.md`, `CONTRIBUTING.md`
- `CODE_OF_CONDUCT.md`, `SECURITY.md`

## 代码扩展名识别

| 扩展名 | 语言 |
|--------|------|
| `.py` | Python |
| `.js`, `.jsx` | JavaScript |
| `.ts`, `.tsx` | TypeScript |
| `.java`, `.kt` | Java/Kotlin |
| `.go` | Go |
| `.rs` | Rust |
| `.c`, `.cpp`, `.h` | C/C++ |
| `.rb` | Ruby |
| `.php` | PHP |
| `.swift` | Swift |
| `.dart` | Dart |
| `.vue`, `.svelte` | 前端框架 |
| `.sh` | Shell |

## 分析维度

### 基础分析（默认）
- 仓库基本信息（stars、forks、language）
- README 摘要
- 目录结构
- 配置文件识别
- 核心代码文件识别
- 技术栈推断

### 深度分析（--deep）
- 语言分布百分比
- 完整文档列表
- 数据文件识别
- 详细架构洞察

## 环境变量

### 方式一：.env 文件（推荐）

在 skill 目录下创建 `.env` 文件：

```bash
GITHUB_TOKEN="your-github-token-here"
```

脚本会自动加载，无需额外操作。

### 方式二：环境变量

```bash
export GITHUB_TOKEN="your-github-token-here"
```

## 常见问题

### 1. 私有仓库无法访问？
确保 Token 有 `repo` 权限，并且仓库确实授权给该 Token 所属的用户。

### 2. API 速率限制？
认证后限额为 5000 次/小时。检查剩余：
```bash
curl -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/rate_limit
```

### 3. 分析超时？
使用 `--max-files` 限制分析范围，或使用 `--focus` 聚焦特定类型。

### 4. 大型仓库分析？
建议：
```bash
python3 scripts/main.py analyze https://github.com/large/repo \
  --max-files 100 \
  --focus code \
  --output report.md
```

## 典型触发话术

- "帮我分析一下这个 GitHub 仓库：https://github.com/owner/repo"
- "看看这个开源项目的结构"
- "这个项目用到了什么技术栈？"
- "帮我总结一下这个仓库的核心功能"
- "分析一下这个项目的架构"
- "列出这个仓库的所有配置文件"
- "看看这个项目的 README 讲了什么"
