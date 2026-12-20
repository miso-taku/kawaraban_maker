<#
.SYNOPSIS
  バックエンド（API）とフロントエンド（開発サーバー）を、別々のウィンドウで起動する。

.PARAMETER FakeAi
  AIを呼ばず、決まった応答で動かす（APIキー不要）。

.EXAMPLE
  .\scripts\start-dev.ps1
  .\scripts\start-dev.ps1 -FakeAi
#>
param(
    [switch]$FakeAi
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$shell = (Get-Process -Id $PID).Path

if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
    Write-Host 'frontend の依存関係をインストールします...'
    Push-Location (Join-Path $root 'frontend')
    try { npm install } finally { Pop-Location }
}

$backend = 'uv run kawaraban --reload'
if ($FakeAi) { $backend += ' --fake-ai' }

Start-Process $shell -WorkingDirectory $root `
    -ArgumentList '-NoExit', '-Command', "`$Host.UI.RawUI.WindowTitle = 'kawaraban backend'; $backend"
Start-Process $shell -WorkingDirectory (Join-Path $root 'frontend') `
    -ArgumentList '-NoExit', '-Command', "`$Host.UI.RawUI.WindowTitle = 'kawaraban frontend'; npm run dev"

Write-Host 'バックエンド: http://127.0.0.1:8000（API）'
Write-Host 'フロントエンド: http://127.0.0.1:5173（ブラウザで開く）'
Write-Host '止めるときは、それぞれのウィンドウで Ctrl+C を押すか、閉じてください。'
