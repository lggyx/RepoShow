# Shell 脚本帮助文档

## 自动加载脚本

### Bash/Zsh (`scripts/shell.sh`)

```bash
# 方式一：source 到当前会话
source scripts/shell.sh

# 方式二：添加到 ~/.bashrc 或 ~/.zshrc 自动加载
echo 'source /path/to/env-manager/scripts/shell.sh' >> ~/.bashrc
```

### PowerShell (`scripts/shell.ps1`)

```powershell
# 方式一：dot source
. scripts/shell.ps1

# 方式二：添加到 $PROFILE 自动加载
Add-Content $PROFILE "`n. '$(Resolve-Path scripts/shell.ps1)'"
```

## 环境变量自动继承

Python 脚本已内置 `.env` 自动加载逻辑，无需额外 source：

```python
# scripts/main.py 会自动查找并加载：
# 1. scripts/.env
# 2. parent/.env（skill 根目录）
# 3. parent/.env（项目根目录）
```

## 手动加载方式

```bash
# Bash
export $(cat .env | grep -v '^#' | xargs)

# PowerShell
Get-Content .env | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') {
        [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
    }
}
```
