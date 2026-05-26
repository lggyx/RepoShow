# 项目根目录环境加载脚本 (PowerShell)
# 用法: . scripts/load-env.ps1

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$envManager = Join-Path $scriptDir "env-manager"
$shellScript = Join-Path $envManager "scripts/shell.ps1"

if (Test-Path $shellScript) {
    . $shellScript
} else {
    $envPath = Join-Path $scriptDir ".env"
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
        Write-Host "   请先运行: cd $scriptDir\env-manager; python scripts/main.py init"
    }
}
