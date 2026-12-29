$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$PythonCommand = Get-Command py -ErrorAction SilentlyContinue
if ($PythonCommand) {
    $PythonLauncher = "py"
    $PythonArgs = @("-3")
} else {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        Write-Host "Python 3 não foi encontrado. Instale o Python e marque a opção Add Python to PATH." -ForegroundColor Red
        Read-Host "Pressione Enter para sair"
        exit 1
    }
    $PythonLauncher = "python"
    $PythonArgs = @()
}

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Criando ambiente virtual..." -ForegroundColor Cyan
    & $PythonLauncher @PythonArgs -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Não foi possível criar o ambiente virtual." }
}

Write-Host "Instalando dependências..." -ForegroundColor Cyan
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar dependências." }

$env:CONECTA_PREVIEW = "1"
$env:CONECTA_DB_PATH = Join-Path $ProjectRoot "preview_conecta.db"
$env:SECRET_KEY = "local-preview-only-change-before-deploy"
$env:INITIAL_ADMIN_EMAIL = "admin@conectaaula.local"
$env:INITIAL_ADMIN_PASSWORD = "Conecta-Preview-2026!"
$env:INITIAL_ADMIN_NAME = "Administrador de demonstração"
$env:FLASK_RUN_HOST = "127.0.0.1"
$env:PORT = "5000"

$PortInUse = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue
if ($PortInUse) {
    throw "A porta 5000 já está em uso. Feche o outro servidor ou encerre o programa que está usando essa porta e tente novamente."
}

Write-Host "Preparando dados demonstrativos isolados..." -ForegroundColor Cyan
& $VenvPython scripts\seed_preview.py
if ($LASTEXITCODE -ne 0) { throw "Falha ao preparar os dados de demonstração." }

Write-Host ""
Write-Host "Conecta Aula pronto para prévia local." -ForegroundColor Green
Write-Host "Página inicial: http://127.0.0.1:5000"
Write-Host "Admin: admin@conectaaula.local / Conecta-Preview-2026!"
Write-Host "Instituição: escola@demo.conectaaula.local / Escola-Demo-2026!"
Write-Host "Professora: professor@demo.conectaaula.local / Professor-Demo-2026!"
Write-Host ""
Write-Host "O servidor será iniciado em uma janela própria. Para encerrar, pressione Ctrl+C nessa janela."
$ServerProcess = Start-Process -FilePath $VenvPython -ArgumentList "app.py" -WorkingDirectory $ProjectRoot -PassThru
$PreviewUrl = "http://127.0.0.1:5000"
$ServerReady = $false

for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
    try {
        Invoke-WebRequest -Uri $PreviewUrl -UseBasicParsing -TimeoutSec 2 | Out-Null
        $ServerReady = $true
        break
    } catch {
        Start-Sleep -Seconds 1
    }
}

if (-not $ServerReady) {
    Stop-Process -Id $ServerProcess.Id -Force -ErrorAction SilentlyContinue
    throw "O servidor não respondeu em http://127.0.0.1:5000. Confira a janela do servidor."
}

Start-Process $PreviewUrl
