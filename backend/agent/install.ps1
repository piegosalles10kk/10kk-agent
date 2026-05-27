# 10KK Agent Installer (Windows PowerShell)
param(
    [string]$token,
    [string]$master
)

$ErrorActionPreference = "Stop"
$InstallDir = "C:\Program Files\10KK-Agent"
$LogDir = "C:\ProgramData\10KK-Agent"
$InstallLog = "$LogDir\install.log"
$AgentLog = "$LogDir\agent.log"

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Log([string]$Message) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Write-Host $Message
    Add-Content -Path $InstallLog -Value $line
}

if (-not $token -or -not $master) {
    Log "[10KK] Uso: .\install.ps1 -token <enrollToken> -master <ws://backend/ws/agent>"
    exit 1
}

Log "[10KK] Instalando Nexus Agent..."
Log "[10KK] Master: $master"

$BaseUrl = $master -replace "ws://", "http://" -replace "wss://", "https://" -replace "/ws/agent", ""
$AgentExe = "$InstallDir\nexus-agent.exe"

try {
    Get-Process -Name "nexus-agent" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Log "[10KK] Processos antigos encerrados."
} catch {
    Log "[10KK] Aviso ao encerrar processos antigos: $_"
}

try {
    Invoke-WebRequest -UseBasicParsing -Uri "$BaseUrl/downloads/nexus-agent-windows.exe" -OutFile $AgentExe
    Log "[10KK] nexus-agent.exe baixado em $AgentExe."
} catch {
    Log "[10KK] ERRO ao baixar: $_"
    exit 1
}

try {
    $body = @{}
    $headers = @{ "Authorization" = "Bearer $token"; "Content-Type" = "application/json" }
    $resp = Invoke-RestMethod -Uri "$BaseUrl/api/v1/agent/enroll" -Method Post -Headers $headers -Body ($body | ConvertTo-Json)
    $agentToken = $resp.data.nodeToken
    Log "[10KK] Enrollment OK."
} catch {
    Log "[10KK] Enrollment falhou, usando token original. Erro: $_"
    $agentToken = $token
}

Unregister-ScheduledTask -TaskName "10KK-Agent" -Confirm:$false -ErrorAction SilentlyContinue

$CmdArgs = "/c `"`"$AgentExe`" -token `"$agentToken`" -master `"$master`" >> `"$AgentLog`" 2>&1`""
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $CmdArgs -WorkingDirectory $InstallDir
$Trigger = New-ScheduledTaskTrigger -AtStartup
$Principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
$Settings = New-ScheduledTaskSettingsSet `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

try {
    Register-ScheduledTask -TaskName "10KK-Agent" -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Force | Out-Null
    Log "[10KK] Scheduled Task criada como SYSTEM."
} catch {
    Log "[10KK] ERRO ao criar Scheduled Task: $_"
}

try {
    Start-ScheduledTask -TaskName "10KK-Agent"
    Start-Sleep -Seconds 3
    $task = Get-ScheduledTask -TaskName "10KK-Agent"
    Log "[10KK] Agente instalado. Task status: $($task.State)"
} catch {
    Log "[10KK] Nao consegui iniciar pela task, iniciando processo direto: $_"
    Start-Process -FilePath "cmd.exe" -ArgumentList $CmdArgs -WorkingDirectory $InstallDir -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Log "[10KK] Processo iniciado em fallback."
}

Log "[10KK] Logs: $InstallLog e $AgentLog"
