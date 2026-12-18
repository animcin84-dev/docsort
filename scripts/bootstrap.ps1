#requires -Version 5.1
<#
.SYNOPSIS
  Reproducible bootstrap for the local ДокСорт + Ollama stack.

.DESCRIPTION
  1. Creates .env from .env.example with generated secrets if .env is missing.
  2. Checks the host Ollama instance and starts the ДокСорт core (db, broker, app).
  3. Obtains an API token and stores it in .env.
  4. Creates exactly three document types: Договор, Счет на оплату, Отчет.
  5. Pulls the configured model into host Ollama.
  6. Starts the classifier with env-driven setup (no wizard, no web login).

  Prerequisite: Ollama is installed on the host and running (default http://127.0.0.1:11434).

  Safe to re-run: existing document types and an already-pulled model are skipped.

.PARAMETER SkipModelPull
  Skip pulling the Ollama model (useful when it is already present).

.PARAMETER SkipStartAi
  Configure everything but do not start the classifier.
#>
[CmdletBinding()]
param(
  [switch]$SkipModelPull,
  [switch]$SkipStartAi
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Fail([string]$Message) {
  Write-Host "ERROR: $Message" -ForegroundColor Red
  exit 1
}

function Invoke-NativeToLog([string]$FilePath, [string[]]$Arguments, [string]$LogPath) {
  # Windows PowerShell 5.1 turns native stderr into a terminating error when
  # $ErrorActionPreference is Stop, even for Docker's progress/status lines.
  $previous = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    & $FilePath @Arguments *> $LogPath
    return $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $previous
  }
}

function New-RandomSecret([int]$Bytes = 32) {
  $buf = New-Object byte[] $Bytes
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buf)
  return [Convert]::ToBase64String($buf).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function New-RandomPassword([int]$Length = 24) {
  $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
  $bytes = New-Object byte[] 1
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $sb = New-Object System.Text.StringBuilder
  while ($sb.Length -lt $Length) {
    $rng.GetBytes($bytes)
    if ($bytes[0] -lt 248) { [void]$sb.Append($chars[$bytes[0] % $chars.Length]) }
  }
  return $sb.ToString()
}

function Read-EnvLines([string]$Path) {
  return [System.IO.File]::ReadAllLines($Path, (New-Object System.Text.UTF8Encoding($false)))
}

function Write-EnvLines([string]$Path, [string[]]$Lines) {
  [System.IO.File]::WriteAllLines($Path, $Lines, (New-Object System.Text.UTF8Encoding($false)))
}

function Get-EnvValue([string]$Path, [string]$Key) {
  $pattern = '^\s*' + [regex]::Escape($Key) + '=(.*)$'
  foreach ($line in (Read-EnvLines $Path)) {
    if ($line -match $pattern) {
      $v = $Matches[1].Trim()
      if ($v.Length -ge 2 -and (($v.StartsWith("'") -and $v.EndsWith("'")) -or ($v.StartsWith('"') -and $v.EndsWith('"')))) {
        $v = $v.Substring(1, $v.Length - 2)
      }
      return $v
    }
  }
  return $null
}

function Set-EnvValue([string]$Path, [string]$Key, [string]$Value) {
  $lines = [System.Collections.Generic.List[string]]::new()
  $lines.AddRange([string[]](Read-EnvLines $Path))
  $pattern = '^\s*' + [regex]::Escape($Key) + '='
  $replaced = $false
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match $pattern) {
      $lines[$i] = "$Key=$Value"
      $replaced = $true
      break
    }
  }
  if (-not $replaced) { $lines.Add("$Key=$Value") }
  Write-EnvLines $Path ([string[]]$lines)
}

function Invoke-JsonRequest {
  param(
    [string]$Method,
    [string]$Uri,
    [hashtable]$Headers,
    [object]$Payload
  )
  # HttpWebRequest is used instead of Invoke-RestMethod because Windows
  # PowerShell 5.1 decodes UTF-8 JSON responses without a charset parameter as
  # Latin-1, which corrupts Cyrillic document type names. Reading the raw
  # stream with an explicit UTF-8 reader works identically on PS 5.1 and 7.
  $request = [System.Net.HttpWebRequest]::Create($Uri)
  $request.Method = $Method
  $request.Timeout = 60000
  $request.ReadWriteTimeout = 60000
  $request.Accept = 'application/json'
  if ($Headers) {
    foreach ($key in $Headers.Keys) { $request.Headers[[string]$key] = [string]$Headers[$key] }
  }
  if ($null -ne $Payload) {
    $json = $Payload | ConvertTo-Json -Compress -Depth 8
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    $request.ContentType = 'application/json; charset=utf-8'
    $request.ContentLength = $bytes.Length
    $stream = $request.GetRequestStream()
    try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
  }
  try {
    $response = $request.GetResponse()
  } catch [System.Net.WebException] {
    $errorResponse = $_.Exception.Response
    if ($errorResponse) {
      $reader = New-Object System.IO.StreamReader($errorResponse.GetResponseStream(), [System.Text.Encoding]::UTF8)
      try { $body = $reader.ReadToEnd() } finally { $reader.Dispose() }
      throw "HTTP $([int]$errorResponse.StatusCode) for $Method $Uri`: $body"
    }
    throw
  }
  $stream = $response.GetResponseStream()
  $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::UTF8)
  try { $text = $reader.ReadToEnd() } finally { $reader.Dispose(); $response.Close() }
  if ([string]::IsNullOrWhiteSpace($text)) { return $null }
  return ($text | ConvertFrom-Json)
}

# 0. Directories and .env ------------------------------------------------------
foreach ($d in @('consume', 'export', 'test-data', '.logs')) {
  New-Item -ItemType Directory -Force -Path (Join-Path $root $d) | Out-Null
}
$gitkeep = Join-Path $root 'consume\.gitkeep'
if (-not (Test-Path $gitkeep)) { [System.IO.File]::WriteAllText($gitkeep, '') }
$gitkeep = Join-Path $root 'export\.gitkeep'
if (-not (Test-Path $gitkeep)) { [System.IO.File]::WriteAllText($gitkeep, '') }

$envPath = Join-Path $root '.env'
if (-not (Test-Path $envPath)) {
  if (-not (Test-Path (Join-Path $root '.env.example'))) { Fail '.env.example is missing' }
  Copy-Item (Join-Path $root '.env.example') $envPath
  Set-EnvValue $envPath 'POSTGRES_PASSWORD' (New-RandomPassword 28)
  Set-EnvValue $envPath 'PAPERLESS_SECRET_KEY' (New-RandomSecret 48)
  Set-EnvValue $envPath 'PAPERLESS_ADMIN_PASSWORD' (New-RandomPassword 24)
  Set-EnvValue $envPath 'PAPERLESS_AI_ADMIN_PASSWORD' (New-RandomPassword 24)
  Write-Host 'Created .env with generated secrets.'
} else {
  Write-Host 'Using existing .env.'
}

$pgPass = Get-EnvValue $envPath 'POSTGRES_PASSWORD'
if (-not $pgPass -or $pgPass -eq 'change_me_postgres_password') { Fail '.env still has a placeholder POSTGRES_PASSWORD. Fix it or delete .env to regenerate.' }

$publicUrl = Get-EnvValue $envPath 'PAPERLESS_PUBLIC_URL'
if (-not $publicUrl) { $publicUrl = 'http://localhost:8000' }
$publicUrl = $publicUrl.TrimEnd('/')
$ollamaModel = Get-EnvValue $envPath 'OLLAMA_MODEL'
if (-not $ollamaModel) { $ollamaModel = 'qwen2.5:3b' }

# 1. Check host Ollama and start the ДокСорт core ----------------------------
$ollamaPort = Get-EnvValue $envPath 'OLLAMA_HOST_PORT'
if (-not $ollamaPort) { $ollamaPort = '11434' }
$ollamaExe = $null
$ollamaCmd = Get-Command 'ollama' -ErrorAction SilentlyContinue
if ($ollamaCmd) {
  $ollamaExe = $ollamaCmd.Source
} else {
  $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
  if (Test-Path $candidate) { $ollamaExe = $candidate }
}
try {
  $ver = Invoke-RestMethod -Uri "http://127.0.0.1:$ollamaPort/api/version" -TimeoutSec 3
  Write-Host "Host Ollama $($ver.version) is running."
} catch {
  Fail "Ollama is not responding on http://127.0.0.1:$ollamaPort. Start Ollama (or run 'ollama serve') and re-run."
}

Write-Host 'Starting ДокСорт core (db, broker, app)...'
$code = Invoke-NativeToLog 'docker' @('compose', 'up', '-d', '--build', '--quiet-pull', 'db', 'broker', 'app') (Join-Path $root '.logs\bootstrap-core.log')
if ($code -ne 0) {
  Get-Content (Join-Path $root '.logs\bootstrap-core.log') -Tail 30
  Fail 'docker compose up failed for core services. See .logs/bootstrap-core.log.'
}

$deadline = (Get-Date).AddMinutes(10)
while ($true) {
  try {
    $r = Invoke-WebRequest -Uri $publicUrl -UseBasicParsing -TimeoutSec 5
    if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 400) { break }
  } catch { }
  if ((Get-Date) -gt $deadline) { Fail "ДокСорт did not respond at $publicUrl within 10 minutes. Check: docker compose logs app" }
  Start-Sleep -Seconds 3
}
Write-Host 'ДокСорт is responding.'

# 2. Obtain API token ----------------------------------------------------------
$adminUser = Get-EnvValue $envPath 'PAPERLESS_ADMIN_USER'
$adminPass = Get-EnvValue $envPath 'PAPERLESS_ADMIN_PASSWORD'
if (-not $adminUser -or -not $adminPass) { Fail 'PAPERLESS_ADMIN_USER / PAPERLESS_ADMIN_PASSWORD are missing in .env.' }

try {
  $tokenResponse = Invoke-JsonRequest -Method Post -Uri "$publicUrl/api/token/" -Payload @{ username = $adminUser; password = $adminPass }
} catch {
  Fail "Could not obtain API token from $publicUrl/api/token/: $($_.Exception.Message)"
}
$token = $tokenResponse.token
if (-not $token) { Fail 'ДокСорт returned no token.' }
Set-EnvValue $envPath 'PAPERLESS_API_TOKEN' $token
Write-Host 'ДокСорт API token saved to .env.'
$headers = @{ Authorization = "Token $token" }

# 3. Create the three document types ------------------------------------------
$typeNames = @('Договор', 'Счет на оплату', 'Отчет')
$response = Invoke-JsonRequest -Method Get -Uri "$publicUrl/api/document_types/?page_size=100" -Headers $headers
$existing = @()
if ($null -ne $response -and $null -ne $response.PSObject.Properties['results']) {
  $existing = @($response.results | ForEach-Object { $_.name })
} elseif ($response -is [System.Array]) {
  $existing = @($response | ForEach-Object { $_.name })
}
foreach ($name in $typeNames) {
  if ($existing -contains $name) {
    Write-Host "Document type exists: $name"
  } else {
    Invoke-JsonRequest -Method Post -Uri "$publicUrl/api/document_types/" -Headers $headers -Payload @{ name = $name } | Out-Null
    Write-Host "Created document type: $name"
  }
}

# 4. Pull model into host Ollama ----------------------------------------------
if (-not $SkipModelPull) {
  if (-not $ollamaExe) { Fail 'ollama CLI was not found. Add it to PATH or install Ollama for Windows.' }
  Write-Host "Pulling Ollama model $ollamaModel into host Ollama (first run can take a while)..."
  $code = Invoke-NativeToLog $ollamaExe @('pull', $ollamaModel) (Join-Path $root '.logs\bootstrap-ollama-pull.log')
  if ($code -ne 0) {
    Get-Content (Join-Path $root '.logs\bootstrap-ollama-pull.log') -Tail 20
    Fail "ollama pull $ollamaModel failed. See .logs/bootstrap-ollama-pull.log."
  }
  Write-Host 'Ollama model is ready.'
}

if ($SkipStartAi) {
  Write-Host 'SkipStartAi set; classifier was not started.'
  exit 0
}

# 5. Start the classifier (env-driven headless setup) -------------------------
Write-Host 'Starting classifier...'
$code = Invoke-NativeToLog 'docker' @('compose', 'up', '-d', '--build', '--quiet-pull', '--force-recreate', 'classifier') (Join-Path $root '.logs\bootstrap-ai.log')
if ($code -ne 0) {
  Get-Content (Join-Path $root '.logs\bootstrap-ai.log') -Tail 30
  Fail 'docker compose up failed for classifier. See .logs/bootstrap-ai.log.'
}

$deadline = (Get-Date).AddMinutes(3)
while ($true) {
  $health = $null
  try {
    $raw = & docker compose exec -T classifier node -e "fetch('http://127.0.0.1:3000/health').then(r=>r.text()).then(t=>process.stdout.write(t)).catch(e=>{console.error(e);process.exit(1)})" 2>$null
    if ($LASTEXITCODE -eq 0 -and $raw) {
      $health = (($raw | Out-String).Trim() | ConvertFrom-Json)
    }
  } catch { }
  if ($health -and $health.status -eq 'healthy') { break }
  if ($health -and $health.status -eq 'not_configured') {
    Fail 'Classifier is up but reports not_configured. Check .env (PAPERLESS_API_TOKEN, admin credentials, model) and: docker compose logs classifier'
  }
  if ((Get-Date) -gt $deadline) { Fail 'Classifier did not become healthy. Check: docker compose logs classifier' }
  Start-Sleep -Seconds 2
}
Write-Host 'Classifier is healthy and configured.'
Write-Host ''
$previous = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try { & docker compose ps } finally { $ErrorActionPreference = $previous }
Write-Host ''
Write-Host "ДокСорт: $publicUrl"
Write-Host 'Вход в веб-интерфейс выполняется автоматически, логин и пароль не требуются.'
Write-Host 'Служебные учётные данные Web API хранятся в .env (PAPERLESS_ADMIN_USER / PAPERLESS_ADMIN_PASSWORD).'
