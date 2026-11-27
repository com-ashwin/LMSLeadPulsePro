# Start LeadPulse Backend (FastAPI + DB Worker) and Frontend (Vite) in isolated terminals
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; uv run uvicorn app.main:app --host 127.0.0.1 --port 8100 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

Write-Host "LeadPulse starting:"
Write-Host "  Backend API : http://127.0.0.1:8100/docs"
Write-Host "  Frontend UI : http://127.0.0.1:5173"
