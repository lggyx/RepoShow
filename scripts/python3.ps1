# uv python3 wrapper (PowerShell)
# 确保所有 python3 调用都通过 uv 执行
# 放在项目 scripts/ 目录，由 load-env.ps1 加入 PATH

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python3Shim = Join-Path $scriptDir "python3.ps1"

if (Test-Path $python3Shim) {
    & $python3Shim @args
} else {
    Write-Host "错误: 未找到 python3 shim" -ForegroundColor Red
    exit 1
}
