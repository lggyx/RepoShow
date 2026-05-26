#!/bin/bash
# 项目根目录环境加载脚本
# 用法: source scripts/load-env.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_MANAGER="$SCRIPT_DIR/env-manager"

# 将项目 scripts/ 加入 PATH 最前面，确保 python3 通过 uv 执行
export PATH="$SCRIPT_DIR:$PATH"

if [ -f "$ENV_MANAGER/scripts/shell.sh" ]; then
    source "$ENV_MANAGER/scripts/shell.sh"
else
    # fallback: 直接加载 .env
    if [ -f "$SCRIPT_DIR/.env" ]; then
        set -a
        source "$SCRIPT_DIR/.env"
        set +a
        echo "✅ 已加载环境变量: $SCRIPT_DIR/.env"
    else
        echo "⚠️  未找到 .env 文件: $SCRIPT_DIR/.env"
        echo "   请先运行: cd $SCRIPT_DIR/env-manager && python3 scripts/main.py init"
    fi
fi

echo "✅ uv python3 shim 已激活（$SCRIPT_DIR/python3）"
