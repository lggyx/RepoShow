# python3 shim for uv (PowerShell)
# This is the actual shim that gets called when python3 is invoked

if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv run python3 @args
} else {
    Write-Host "错误: 未找到 uv，请先安装 uv" -ForegroundColor Red
    Write-Host "  powershell -ExecutionPolicy ByPass -c `"irm https://astral.sh/install-uv.ps1 | Invoke-Expression`"" -ForegroundColor Yellow
    exit 1
}
