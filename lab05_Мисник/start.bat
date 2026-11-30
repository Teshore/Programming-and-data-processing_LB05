@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment .venv was not found.
    echo Create it first as described in README.md.
    pause
    exit /b 1
)
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 60; $i++) { try { $c = New-Object Net.Sockets.TcpClient('127.0.0.1', 8501); $c.Close(); Start-Process 'http://127.0.0.1:8501'; break } catch { Start-Sleep -Milliseconds 500 } }"
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.headless true
pause
