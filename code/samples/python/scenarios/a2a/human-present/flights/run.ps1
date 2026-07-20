param(
  [string]$PaymentMethod = "CARD"
)

$ErrorActionPreference = "Stop"

$env:PAYMENT_METHOD = $PaymentMethod
$AgentsDir = "code/samples/python/src/roles"
$LogDir = ".logs"
$TempDbDir = if ($env:TEMP_DB_DIR) { $env:TEMP_DB_DIR } else { Join-Path (Get-Location) ".temp-db" }
$env:ADK_FIXED_APP_NAME = "flight_shopping_agent"

function Invoke-CheckedCommand {
  param(
    [string]$FilePath,
    [string[]]$CommandArgs
  )

  & $FilePath @CommandArgs
  if ($LASTEXITCODE -ne 0) {
    throw "$FilePath $($CommandArgs -join ' ') failed with exit code $LASTEXITCODE."
  }
}

if (-not (Test-Path $AgentsDir)) {
  throw "Directory '$AgentsDir' not found. Run this script from the repository root."
}

if (Test-Path ".env") {
  Get-Content ".env" | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
      return
    }
    $parts = $line.Split("=", 2)
    [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
  }
}

$useVertex = if ($env:GOOGLE_GENAI_USE_VERTEXAI) { $env:GOOGLE_GENAI_USE_VERTEXAI.ToLowerInvariant() } else { "" }
if (-not $env:GOOGLE_API_KEY -and $useVertex -ne "true") {
  throw "Please set GOOGLE_API_KEY or set GOOGLE_GENAI_USE_VERTEXAI=true."
}

Write-Host "Setting up the Python virtual environment..."
if (-not (Test-Path ".venv")) {
  Invoke-CheckedCommand "uv" @("venv")
}

Write-Host "Installing project in editable mode..."
Invoke-CheckedCommand "uv" @("pip", "install", "-e", ".")

Write-Host "Syncing virtual environment with uv sync..."
Invoke-CheckedCommand "uv" @("sync", "--package", "ap2-samples")

Write-Host "Applying ADK UI patch for the flight demo..."
Invoke-CheckedCommand "uv" @("run", "--no-sync", "--package", "ap2-samples", "python", "code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py")

New-Item -ItemType Directory -Force $LogDir | Out-Null
Get-ChildItem $LogDir -File -ErrorAction SilentlyContinue | Remove-Item -Force

if (Test-Path $TempDbDir) {
  Remove-Item -Recurse -Force $TempDbDir
}
New-Item -ItemType Directory -Force $TempDbDir | Out-Null
$env:TEMP_DB_DIR = $TempDbDir
$env:AGENT_PROVIDER_PUBLIC_KEY_PATH = Join-Path $TempDbDir "agent_provider_signing_key.pub"
$env:NO_PROXY = "*"
$env:no_proxy = "*"

$uvArgsPrefix = @("run", "--no-sync")
if (Test-Path ".env") {
  $uvArgsPrefix += @("--env-file", ".env")
}
$uvArgsPrefix += @("--package", "ap2-samples")

function Start-Ap2Process {
  param(
    [string]$Name,
    [string[]]$CommandArgs,
    [string]$OutLog,
    [string]$ErrLog
  )

  Write-Host "-> Starting $Name"
  $process = Start-Process `
    -FilePath "uv" `
    -ArgumentList ($uvArgsPrefix + $CommandArgs) `
    -RedirectStandardOutput $OutLog `
    -RedirectStandardError $ErrLog `
    -PassThru `
    -WindowStyle Hidden
  return $process
}

$processes = @()
$processes += Start-Ap2Process "Flight Merchant Agent (port 8001)" @("python", "-m", "roles.flight_merchant_agent") "$LogDir/flight_merchant_agent.out.log" "$LogDir/flight_merchant_agent.err.log"
$processes += Start-Ap2Process "Credentials Provider (port 8002)" @("python", "-m", "roles.credentials_provider_agent") "$LogDir/credentials_provider_agent.out.log" "$LogDir/credentials_provider_agent.err.log"
$processes += Start-Ap2Process "Card Processor Agent (port 8003)" @("python", "-m", "roles.merchant_payment_processor_agent") "$LogDir/mpp_agent.out.log" "$LogDir/mpp_agent.err.log"
$processes += Start-Ap2Process "ADK Web UI (port 8000)" @("python", "code/samples/python/scenarios/a2a/human-present/flights/adk_web_windows.py", "web", "--host", "0.0.0.0", $AgentsDir) "$LogDir/adk_web.out.log" "$LogDir/adk_web.err.log"

$processes | Select-Object Id, ProcessName, StartTime | Format-Table
$processes.Id | Set-Content "$LogDir/flights-demo.pids"

Write-Host ""
Write-Host "Flight booking demo is starting."
Write-Host "Open http://localhost:8000/dev-ui."
Write-Host "Logs are in $LogDir. PIDs are in $LogDir/flights-demo.pids."
