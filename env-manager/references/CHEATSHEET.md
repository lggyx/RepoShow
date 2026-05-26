# 环境管理器快速参考

## 命令速查

```bash
# 初始化 .env 文件
python3 scripts/main.py init

# 强制覆盖
python3 scripts/main.py init --force

# 设置变量
python3 scripts/main.py set GITHUB_TOKEN "ghp_xxx"
python3 scripts/main.py set RACCOON_API_TOKEN "xxx"

# 检查状态
python3 scripts/main.py check

# 列出所有变量
python3 scripts/main.py list

# 验证单个变量
python3 scripts/main.py validate GITHUB_TOKEN

# 生成 shell source 脚本
python3 scripts/main.py source --shell bash
python3 scripts/main.py source --shell powershell
```

## 支持的变量

| 变量 | 必需 | 使用方 | 说明 |
|------|------|--------|------|
| `GITHUB_TOKEN` | 是 | github-repo-decon | GitHub Personal Access Token |
| `RACCOON_API_TOKEN` | 是 | raccoon-ppt | 小浣熊 PPT API Token |
| `RACCOON_API_HOST` | 否 | raccoon-ppt | 小浣熊 API 地址 |

## 典型工作流

```bash
# 1. 初始化
python3 scripts/main.py init

# 2. 配置变量
python3 scripts/main.py set GITHUB_TOKEN "ghp_xxxxxxxxxxxx"
python3 scripts/main.py set RACCOON_API_TOKEN "your-raccoon-token"

# 3. 验证
python3 scripts/main.py check

# 4. 在其他 skill 中使用（自动加载 .env）
python3 scripts/main.py auth-check  # github-repo-decon
```

## Shell 自动加载

### Bash/Zsh
```bash
source scripts/shell.sh
```

### PowerShell
```powershell
. scripts/shell.ps1
```

## 故障排查

### Token 格式错误
- GitHub Token 应以 `ghp_` 或 `github_pat_` 开头
- 最小长度 10 字符

### 环境变量未生效
1. 检查 `.env` 文件是否在项目根目录
2. 使用 `check` 命令验证
3. 对于非 Python 脚本，使用 `source` 命令加载

### API 速率限制
- GitHub: 认证后 5000 次/小时
- 小浣熊: 参考官方文档
