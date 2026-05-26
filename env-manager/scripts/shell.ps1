# 自动加载项目环境变量
# 将此脚本 source 到当前 PowerShell 会话

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Resolve-Path "$scriptDir\.."
$envPath = Join-Path $projectRoot ".env"

if (Test-Path $envPath) {
    Get-Content $envPath | ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim().Trim('"').Trim("'")
            [System.Environment]::SetEnvironmentVariable($key, $value, 'Process')
        }
    }
    Write-Host "✅ 已加载环境变量: $envPath"
} else {
    Write-Host "⚠️  未找到 .env 文件: $envPath"
    Write-Host "   请先运行: python scripts/main.py init"
}
