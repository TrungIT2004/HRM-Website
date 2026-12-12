# Run the HRM dev stack locally: .\dev.ps1
# PostgreSQL and Redis are expected to already be running on localhost.
$root = $PSScriptRoot

Start-Process powershell -WorkingDirectory "$root\backend" -ArgumentList '-NoExit', '-Command', 'mvn spring-boot:run'
Start-Process powershell -WorkingDirectory "$root\ai-service" -ArgumentList '-NoExit', '-Command', '.\.venv\Scripts\python.exe main.py'
Start-Process powershell -WorkingDirectory "$root\HRM Website" -ArgumentList '-NoExit', '-Command', 'npm run dev'

Write-Host "Starting: web http://localhost:3000 | API http://localhost:8080 | AI http://localhost:8000"
