# 项目根目录环境加载脚本 (PowerShell)
# 用法: . scripts/load-env.ps1

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$envManager = Join-Path $scriptDir "env-manager"
$shellScript = Join-Path $envManager "scripts/shell.ps1"

# 将项目 scripts/ 加入 PATH 最前面，确保 python3 通过 uv 执行
$currentPath = [System.Environment]::GetEnvironmentVariable("Path", "Process")
if ($currentPath -notlike "*$scriptDir*") {
    [System.Environment]::SetEnvironmentVariable("Path", "$scriptDir;$currentPath", "Process")
    Write-Host "✅ uv python3 shim 已激活（$scriptDir\python3.cmd）"
}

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
