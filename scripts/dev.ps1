# MIDCRUSH-JARVIS 5.0 — One-command Windows dev launcher
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "[JARVIS 5.0] Starting Python FastAPI + WebSocket engine bridge on http://127.0.0.1:8765 ..." -ForegroundColor Magenta
$Bridge = Start-Process -FilePath "python" -ArgumentList "$Root\engine\run_bridge.py" -WorkingDirectory "$Root\engine" -PassThru

try {
    Set-Location "$Root\apps\desktop"
    Write-Host "[JARVIS 5.0] Starting Vite desktop UI on http://localhost:5173 ..." -ForegroundColor Cyan
    npm run dev
} finally {
    if ($Bridge -and !$Bridge.HasExited) {
        Write-Host "[JARVIS 5.0] Stopping engine bridge..."
        Stop-Process -Id $Bridge.Id -Force -ErrorAction SilentlyContinue
    }
}
