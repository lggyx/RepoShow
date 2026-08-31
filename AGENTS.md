# AGENTS.md — RepoShow 项目规则（唯一规则源）

> 本文件是所有 AI 编码工具（Claude Code / Gemini CLI / Cursor / Windsurf /
> OpenCode / Aider / Continue / GitHub Copilot 等）共享的唯一项目规则来源。
> 其他位置的 agent 配置文件都是指向本文件的薄指针，规则只在此处维护一份。

## 1. 项目概览

RepoShow 将任意 GitHub 仓库转化为 PPT 演示文稿，采用**纯 Python 的两段式开源链路**：

1. **大纲生成**：仓库分析（README / 目录树 / 语言构成 / commits 活跃度，走 GitHub REST API）
   → LLM（OpenAI 兼容接口，渠道可配）→ 结构化大纲 JSON（pydantic schema 校验，失败自动带反馈重试一次）；
2. **渲染**：python-pptx 按主题模板渲染 .pptx（内置极简白 / 深色科技 / 学术风三套模板）；
   可选 Marp 输出 HTML（自动检测 node 环境，缺省跳过）。

不依赖任何第三方 PPT 云服务，不引入 node 构建链。

## 2. 目录结构

```
RepoShow/
├── pyproject.toml            # 包定义（console script: reposhow）
├── src/reposhow/
│   ├── cli.py                # CLI 入口：generate / analyze / init
│   ├── config.py             # .env 解析、Settings、密钥脱敏
│   ├── errors.py             # 统一错误层级（错误 + 重试建议）
│   ├── analysis.py           # GitHub 仓库分析（urllib + 超时，5 个 API 请求）
│   ├── outline.py            # 大纲 schema + prompt 组装 + OpenAI 兼容 LLM 客户端
│   ├── init_cmd.py           # reposhow init（.env 模板/合并 + 连通性检查）
│   └── render/
│       ├── themes.py         # 三套主题定义
│       ├── pptx_renderer.py  # python-pptx 渲染 + read_structure 读回校验
│       └── marp.py           # 可选 Marp（自动检测，缺省跳过）
├── tests/                    # pytest（外部交互全部打桩，无网络）
└── AGENTS.md                 # 本文件（唯一规则源）
```

## 3. 常用命令

```bash
uv sync                                   # 安装依赖（Python 3.12，自动创建 .venv）
uv run pytest                             # 跑全部测试
uv run reposhow init                      # 初始化/校验 .env
uv run reposhow analyze owner/repo        # 仅生成仓库分析报告
uv run reposhow generate owner/repo       # 全链路生成 PPT
  # --theme minimal|dark|academic  --style  --audience  --max-slides
  # --format pptx|marp|both  -o 输出目录  --branch  --token  --env-file  --debug
uv tool install .                         # 全局安装 reposhow 命令
```

## 4. 硬性约束

- **工具链**: Python 3.12 + uv，不引入 node 构建（Marp 仅为运行时可选检测）；
- **依赖新增**: 仅限 python-pptx / pydantic（httpx 若已存在可复用）；网络一律用
  stdlib urllib 且必须带超时；
- **密钥安全**: GITHUB_TOKEN / OPENAI_* 只从 .env 或环境变量读取；
  禁止任何密钥字面量进入代码、日志、输出、提交；展示时必须脱敏
  （`config.mask`，前 4 位...后 4 位）；
- **错误处理**: 新增功能必须抛出 `errors.RepoShowError` 体系内的错误，并携带
  中文「建议」；CLI 层保证无堆栈泄漏（--debug 除外）；
- **测试**: 外部交互（GitHub API / LLM / 网络）一律打桩；渲染类测试用
  `render.read_structure` 读回校验；改完必须 `uv run pytest` 全绿。

## 5. 开发约定

- Conventional Commits（feat/fix/refactor/docs/build/test/chore），
  一个功能单元一个提交；提交信息说明动机与验证方式；
- 每个功能单元的验证闭环：实现 → pytest 全绿 → 真实环境运行时验证
  （真实仓库走 GitHub API；LLM 无配置时用本地打桩服务器）→ 再提交；
- 大纲 JSON 的字段语义变化必须同步更新 `outline.OUTLINE_SYSTEM_PROMPT` 与测试；
- 渲染 shape 命名（`reposhow-*`）是读回校验的契约，勿随意改名。

## 6. 文档与配置

- `README.md`：面向使用者的中文文档（安装、配置、使用、模板效果）；
- `AGENTS.md`：本文件，agent 规则唯一来源；
- 薄指针文件（只含一行引用，规则改动无需同步）：
  `CLAUDE.md`、`GEMINI.md`、`.cursor/rules/reposhow.mdc`、
  `.windsurf/rules/reposhow.md`、`.opencode/AGENTS.md`、
  `.aider.instructions.md`、`.github/copilot-instructions.md`、
  `.continue/config.json`；
- `.env.example`：环境变量模板；`.env` 永不入库（已在 .gitignore）。
