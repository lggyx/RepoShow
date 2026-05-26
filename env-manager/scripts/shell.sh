#!/bin/bash
# 自动加载项目环境变量
# 将此脚本 source 到当前 shell 会话

PROJECT_ROOT="${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ENV_FILE="$PROJECT_ROOT/.env"

if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
    echo "✅ 已加载环境变量: $ENV_FILE"
else
    echo "⚠️  未找到 .env 文件: $ENV_FILE"
    echo "   请先运行: python3 scripts/main.py init"
fi
