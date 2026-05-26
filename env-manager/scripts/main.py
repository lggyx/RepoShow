#!/usr/bin/env python3

import argparse
import os
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple


REQUIRED_VARS = {
    "GITHUB_TOKEN": {
        "description": "GitHub Personal Access Token",
        "required_by": ["github-repo-decon"],
        "validate": lambda v: len(v) >= 10 and v.startswith(("ghp_", "github_pat_")),
        "hint": "从 https://github.com/settings/tokens 生成",
    },
    "RACCOON_API_TOKEN": {
        "description": "小浣熊 PPT API Token",
        "required_by": ["raccoon-ppt"],
        "validate": lambda v: len(v) >= 10,
        "hint": "从小浣熊平台获取",
    },
    "RACCOON_API_HOST": {
        "description": "小浣熊 API 地址",
        "required_by": ["raccoon-ppt"],
        "required": False,
        "default": "https://xiaohuanxiong.com",
        "validate": lambda v: v.startswith("http"),
        "hint": "默认值: https://xiaohuanxiong.com",
    },
}

SHELL_TEMPLATES = {
    "bash": """# 自动加载项目环境变量
export PROJECT_ROOT="{project_root}"
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a
    source "$PROJECT_ROOT/.env"
    set +a
fi
""",
    "zsh": """# 自动加载项目环境变量
export PROJECT_ROOT="{project_root}"
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a
    source "$PROJECT_ROOT/.env"
    set +a
fi
""",
    "powershell": """# 自动加载项目环境变量
$envPath = "{project_root}\\.env"
if (Test-Path $envPath) {{
    Get-Content $envPath | ForEach-Object {{
        if ($_ -match '^([^=]+)=(.*)$') {{
            [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
        }}
    }}
}}
""",
}


def find_project_root(start: Path) -> Optional[Path]:
    """向上查找项目根目录（包含 .git 或多个 skill 目录）"""
    current = start.resolve()
    for _ in range(6):
        if (current / ".git").is_dir() or (current / "raccoon-ppt-skill").is_dir():
            return current
        if current.parent == current:
            break
        current = current.parent
    return start.resolve().parent.parent


def load_env_file(env_path: Path) -> Dict[str, str]:
    """加载 .env 文件，返回键值对"""
    result = {}
    if not env_path.is_file():
        return result
    with env_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip("\"'")
            if key:
                result[key] = value
    return result


def save_env_file(env_path: Path, data: Dict[str, str]) -> None:
    env_path.parent.mkdir(parents=True, exist_ok=True)
    with env_path.open("w", encoding="utf-8") as fh:
        for key, value in data.items():
            fh.write(f'{key}="{value}"\n')


def mask_value(value: str) -> str:
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def get_runtime_status() -> Dict[str, Optional[str]]:
    return {key: os.environ.get(key) for key in REQUIRED_VARS}


def get_file_status(project_root: Path) -> Dict[str, Optional[str]]:
    env_data = load_env_file(project_root / ".env")
    return {key: env_data.get(key) for key in REQUIRED_VARS}


def cmd_init(args: argparse.Namespace) -> int:
    project_root = find_project_root(Path(args.dir) if args.dir else Path.cwd())
    env_path = project_root / ".env"

    if env_path.exists() and not args.force:
        print(f".env 文件已存在: {env_path}")
        print("使用 --force 可覆盖")
        return 0

    existing = load_env_file(env_path)
    for key, info in REQUIRED_VARS.items():
        if key not in existing:
            existing[key] = ""

    save_env_file(env_path, existing)
    print(f"✅ 已创建/更新 .env 文件: {env_path}")
    print("")
    print("请编辑该文件填入实际值：")
    for key, info in REQUIRED_VARS.items():
        required = "（必需）" if info.get("required", True) else "（可选）"
        existing_val = existing.get(key, "")
        status = "已设置" if existing_val else "未设置"
        print(f"  {key} {required} - {status}")
        if info.get("hint"):
            print(f"    提示: {info['hint']}")
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    project_root = find_project_root(Path.cwd())
    env_path = project_root / ".env"
    key = args.key.upper()
    value = args.value

    if key not in REQUIRED_VARS:
        print(f"⚠️ 未知的环境变量: {key}")
        print(f"已知变量: {', '.join(REQUIRED_VARS.keys())}")
        return 1

    env_data = load_env_file(env_path)
    env_data[key] = value
    save_env_file(env_path, env_data)
    os.environ[key] = value

    masked = mask_value(value)
    print(f"✅ 已设置 {key}={masked}")
    print(f"   写入到: {env_path}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project_root = find_project_root(Path.cwd())
    file_status = get_file_status(project_root)
    runtime_status = get_runtime_status()

    print("🔧 环境变量检查结果：")
    print("")

    all_ok = True
    for key, info in REQUIRED_VARS.items():
        file_val = file_status.get(key)
        runtime_val = runtime_status.get(key)
        required = info.get("required", True)
        label = f"{key}（{'必需' if required else '可选'}）"

        if runtime_val:
            display = mask_value(runtime_val)
            tag = "✅ 已加载"
        elif file_val:
            display = mask_value(file_val)
            tag = "⚠️  文件中有值但未加载到当前进程"
        else:
            display = "未设置"
            tag = "❌ 未设置" if required else "⚠️  未设置"

        print(f"{tag}  {label}")
        print(f"         当前值: {display}")

        if info.get("validate") and (file_val or runtime_val):
            val = runtime_val or file_val
            try:
                if not info["validate"](val):
                    print(f"         ⚠️  格式可能不正确")
                    if info.get("hint"):
                        print(f"         提示: {info['hint']}")
                    all_ok = False
                else:
                    print(f"         ✅ 格式验证通过")
            except Exception as exc:
                print(f"         ⚠️  验证失败: {exc}")
                all_ok = False

        if required and not (file_val or runtime_val):
            all_ok = False
            if info.get("hint"):
                print(f"         提示: {info['hint']}")

        print("")

    if all_ok:
        print("所有必需的环境变量已就绪。")
    else:
        print("部分环境变量未配置，请使用:")
        print(f"  python3 scripts/main.py set <KEY> <VALUE>")
        print(f"  或手动编辑: {project_root / '.env'}")
    return 0 if all_ok else 1


def cmd_source(args: argparse.Namespace) -> int:
    project_root = find_project_root(Path.cwd())
    shell = args.shell.lower()
    if shell not in SHELL_TEMPLATES:
        print(f"不支持的 shell: {shell}，可选: {', '.join(SHELL_TEMPLATES.keys())}")
        return 1

    template = SHELL_TEMPLATES[shell]
    project_root_str = str(project_root).replace("\\", "\\\\")
    output = template.format(project_root=project_root_str)
    print(output)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    key = args.key.upper()
    value = os.environ.get(key)
    if not value:
        print(f"❌ 环境变量 {key} 未设置")
        return 1

    info = REQUIRED_VARS.get(key)
    if not info:
        print(f"⚠️  未知变量: {key}")
        return 1

    if info.get("validate") and not info["validate"](value):
        print(f"❌ {key} 格式验证失败")
        if info.get("hint"):
            print(f"   提示: {info['hint']}")
        return 1

    print(f"✅ {key} 验证通过（{mask_value(value)}）")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    project_root = find_project_root(Path.cwd())
    file_status = get_file_status(project_root)

    print("📋 项目环境变量配置：")
    print("")
    for key, info in REQUIRED_VARS.items():
        val = file_status.get(key, "")
        status = "✅ 已配置" if val else "❌ 未配置"
        required = "（必需）" if info.get("required", True) else "（可选）"
        desc = info.get("description", key)
        print(f"{status}  {key} {required} - {desc}")
        print(f"         使用方: {', '.join(info.get('required_by', []))}")
    print("")
    print(f"配置文件: {project_root / '.env'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Project Environment Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="初始化 .env 文件")
    init.add_argument("--dir", help="项目目录（默认自动检测）")
    init.add_argument("--force", action="store_true", help="覆盖已存在的文件")
    init.set_defaults(func=cmd_init)

    set_cmd = subparsers.add_parser("set", help="设置环境变量")
    set_cmd.add_argument("key", help="环境变量名")
    set_cmd.add_argument("value", help="环境变量值")
    set_cmd.set_defaults(func=cmd_set)

    check = subparsers.add_parser("check", help="检查环境变量状态")
    check.set_defaults(func=cmd_check)

    validate = subparsers.add_parser("validate", help="验证单个环境变量")
    validate.add_argument("key", help="环境变量名")
    validate.set_defaults(func=cmd_validate)

    list_cmd = subparsers.add_parser("list", help="列出所有环境变量配置")
    list_cmd.set_defaults(func=cmd_list)

    source = subparsers.add_parser("source", help="输出 shell source 脚本")
    source.add_argument("--shell", choices=["bash", "zsh", "powershell"], default="bash", help="目标 shell")
    source.set_defaults(func=cmd_source)

    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
