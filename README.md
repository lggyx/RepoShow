# RepoShow

> 将任意 GitHub 开源仓库快速转化为 PPT 演示文稿 —— 纯 Python 开源两段式链路：
> **仓库分析 → LLM 大纲 → python-pptx 渲染**，不依赖任何第三方 PPT 云服务。

## 效果预览

以下截图均由 RepoShow 对真实仓库 [lggyx/supplyguard](https://github.com/lggyx/supplyguard)
全链路生成（分析真实 GitHub 数据 + LLM 大纲 + 三套模板渲染）：

| 极简白 | 深色科技 | 学术风 |
|:---:|:---:|:---:|
| ![极简白封面](docs/screenshots/minimal-01-cover.png) | ![深色科技封面](docs/screenshots/dark-01-cover.png) | ![学术风封面](docs/screenshots/academic-01-cover.png) |
| ![极简白内容页](docs/screenshots/minimal-02-content.png) | ![深色科技内容页](docs/screenshots/dark-02-content.png) | ![学术风内容页](docs/screenshots/academic-02-content.png) |

每页均写入演讲备注（PowerPoint 备注视图可见），内容页自带页码。

## 工作原理

```
GitHub 仓库                LLM（OpenAI 兼容）           python-pptx
┌──────────────┐   素材   ┌──────────────┐   大纲 JSON   ┌──────────────┐
│ 仓库分析      │ ───────> │ 大纲生成      │ ───────────> │ 模板渲染      │ ──> .pptx
│ README/目录/  │          │ schema 校验， │              │ 3 套主题模板  │
│ 语言/commits  │          │ 失败自动重试  │              │ 演讲备注/页码 │
└──────────────┘          └──────────────┘              └──────────────┘
```

- **仓库分析**：GitHub REST API（一次分析约 5 个请求），输出结构化素材：仓库元信息、
  README 节选、目录树、语言构成、commits 活跃度（周均次数、最近提交主题）；
- **大纲生成**：OpenAI 兼容接口（`OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_MODEL`，
  渠道可配，DeepSeek / Qwen / GLM 等均可），产出严格 schema 校验的结构化大纲
  （章节 / 页面 / 要点 / 演讲备注）；校验失败自动携带错误反馈重试一次；
- **模板渲染**：python-pptx 渲染 16:9 .pptx，内置**极简白 / 深色科技 / 学术风**三套主题，
  演讲备注、页码、中文字体（含东亚字体声明）均已处理；
- **可选 Marp**：`--format marp` 额外产出 Marp Markdown；检测到 node/marp-cli 时可导出
  HTML，缺省自动跳过（设计行为）。

## 快速开始

### 1. 安装

```bash
git clone https://github.com/lggyx/repo-show.git
cd repo-show
uv sync                     # Python 3.12 + uv 工具链，自动创建虚拟环境
```

推荐全局安装，之后任意目录可用 `reposhow` 命令：

```bash
uv tool install .
```

### 2. 配置环境

```bash
uv run reposhow init        # 或全局安装后直接 reposhow init
```

`init` 会：

- 在当前目录生成带注释的 `.env` 模板（已存在则只补缺失键，绝不覆盖已有值）；
- 实测 `GITHUB_TOKEN`（调用 GitHub `/rate_limit`，显示剩余配额）；
- 实测 LLM 渠道连通性（调用 `{OPENAI_BASE_URL}/models`），失败给出修正建议。

也可直接编辑 `.env`：

```env
GITHUB_TOKEN="ghp_xxx"                 # 可选，未配置限 60 次/小时，配置后 5000 次/小时
OPENAI_API_KEY="sk_xxx"                # 必需，LLM 渠道密钥
OPENAI_BASE_URL="https://api.deepseek.com/v1"   # 可选，默认 https://api.openai.com/v1
OPENAI_MODEL="deepseek-chat"           # 必需，模型名
OPENAI_TIMEOUT="90"                    # 可选，秒
```

### 3. 生成 PPT

```bash
reposhow generate lggyx/supplyguard
# 输出:
#   output/supplyguard-minimal.pptx    演示文稿
#   output/supplyguard-outline.json    大纲 JSON（可人工修订）
```

常用参数：

```bash
reposhow generate owner/repo \
  --theme dark \                # 主题: minimal | dark | academic
  --style "项目汇报" \           # 演示风格（传给 LLM）
  --audience "投资人" \          # 目标受众（传给 LLM）
  --max-slides 16 \             # 内容页上限（默认 12）
  --format both \               # pptx | marp | both（marp 需 node，缺省跳过）
  -o ./output                   # 输出目录
```

其他命令：

```bash
reposhow analyze owner/repo           # 仅生成仓库分析报告（Markdown / --json）
reposhow init --check-only            # 只检查配置，不写文件
reposhow --version
```

## 错误处理与重试建议

所有错误均输出友好的中文「错误 + 建议」，绝无堆栈泄漏（`--debug` 除外）：

| 场景 | 行为 |
|------|------|
| 仓库不存在 / 私有仓无权限 | 提示检查拼写；私有仓需具备 repo 权限的 `GITHUB_TOKEN` |
| GitHub 限流（HTTP 403） | 提示稍后重试或配置 Token 提升限额 |
| LLM 未配置 | 提示运行 `reposhow init` 并填写 `OPENAI_*` |
| LLM 超时 | 建议调大 `OPENAI_TIMEOUT` 或检查网络/代理 |
| LLM 返回不合法 JSON / 大纲 schema 不合格 | 自动携带错误反馈重试一次；仍失败建议更换模型 |
| 输出目录不可写 | 提示检查目录权限 |

## 项目结构

```
RepoShow/
├── pyproject.toml            # 包定义（console script: reposhow，支持 uv tool install）
├── src/reposhow/
│   ├── cli.py                # CLI: generate / analyze / init
│   ├── config.py             # .env 解析、Settings、密钥脱敏
│   ├── errors.py             # 统一错误层级（错误 + 建议）
│   ├── analysis.py           # GitHub 仓库分析
│   ├── outline.py            # 大纲 schema + prompt + OpenAI 兼容客户端
│   ├── init_cmd.py           # reposhow init
│   └── render/               # themes / pptx_renderer / marp（可选）
├── tests/                    # pytest（外部交互全部打桩）
├── docs/screenshots/         # 三套模板效果截图
└── AGENTS.md                 # AI 编码工具唯一规则源（其他工具配置为薄指针）
```

## 开发

```bash
uv sync
uv run pytest                # 107 项测试：schema / prompt / 渲染读回 / CLI / init
```

- 运行时验证方式：真实仓库走 GitHub API 实测；LLM 可用本地打桩的
  OpenAI 兼容服务器验证全链路；
- AI 编码工具的规则统一收敛在 [AGENTS.md](AGENTS.md)（唯一规则源），
  `CLAUDE.md` / `GEMINI.md` / `.cursor/` / `.windsurf/` / `.opencode/` /
  `.aider.instructions.md` / `.github/copilot-instructions.md` / `.continue/`
  均为指向它的薄指针文件。

## 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `GITHUB_TOKEN` | 可选（推荐） | GitHub PAT；公开仓库可不配置（60 次/小时） |
| `OPENAI_API_KEY` | 必需 | OpenAI 兼容渠道 API Key |
| `OPENAI_BASE_URL` | 否 | 默认 `https://api.openai.com/v1`，可指向任意兼容渠道 |
| `OPENAI_MODEL` | 必需 | 模型名，如 `gpt-4o-mini` / `deepseek-chat` / `qwen-plus` |
| `OPENAI_TIMEOUT` | 否 | LLM 请求超时秒数，默认 90 |

## License

Apache-2.0
