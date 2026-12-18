#requires -Version 5.1
<#
  Verifies the visible ДокСорт branding and the no-login browser flow.
#>
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
$base = 'http://localhost:8000'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$tmp = Join-Path $env:TEMP ("docsort-verify-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$jar = Join-Path $tmp 'cookies.txt'

function Get-CurlText {
  param(
    [Parameter(Mandatory)][string]$Url,
    [string]$OutFile,
    [switch]$SaveCookies,
    [switch]$SendCookies
  )
  if (-not $OutFile) { $OutFile = Join-Path $tmp 'response.tmp' }
  $curlArgs = @('--compressed', '-s', '-o', $OutFile, '-w', '%{http_code}')
  if ($SaveCookies) { $curlArgs += @('-c', $jar) }
  if ($SendCookies) { $curlArgs += @('-b', $jar) }
  $curlArgs += $Url
  $code = [int]$(& curl.exe @curlArgs)
  $text = if (Test-Path $OutFile) { [System.IO.File]::ReadAllText($OutFile, $utf8) } else { '' }
  return @{ Code = $code; Text = $text }
}

$failures = New-Object System.Collections.Generic.List[string]
function Check([bool]$condition, [string]$message) {
  if ($condition) { Write-Host "PASS: $message" }
  else { Write-Host "FAIL: $message"; $failures.Add($message) | Out-Null }
}

try {
  # 1. Root HTML: auto-login session + branded title
  $root = Get-CurlText -Url "$base/" -SaveCookies
  Check ($root.Code -eq 200) "root page HTTP 200 (got $($root.Code))"
  Check ($root.Text -match '<title>\s*ДокСорт\s*</title>') 'HTML title is ДокСорт'
  Check ($root.Text -cnotmatch 'Paperless') 'HTML contains no Paperless brand strings'
  Check ($root.Text -match 'id="docsort-tour-host"' -and $root.Text -match 'docsort-tour-button') 'replay-tour button markup is present'

  # 2. Browser session is authenticated automatically; ui settings expose brand
  try {
    $ui = Get-CurlText -Url "$base/api/ui_settings/" -SendCookies
    $settings = $ui.Text | ConvertFrom-Json
    Check ($ui.Code -eq 200 -and $settings.settings.app_title -eq 'ДокСорт') 'ui_settings accessible without login and app_title=ДокСорт'
    Check ($settings.settings.app_logo -eq '/logo/logo.png') 'ui_settings app_logo=/logo/logo.png'
  } catch {
    Check $false "ui_settings request failed: $($_.Exception.Message)"
  }

  # 3. Assets
  $favCode = [int](curl.exe -s -o NUL -w "%{http_code}" "$base/favicon.ico")
  $logoCode = [int](curl.exe -s -o NUL -w "%{http_code}" "$base/logo/logo.png")
  Check ($favCode -eq 200) "favicon served (HTTP $favCode)"
  Check ($logoCode -eq 200) "logo served (HTTP $logoCode)"

  $manifestRaw = (Get-CurlText -Url "$base/static/frontend/ru-RU/manifest.webmanifest").Text
  $manifest = $manifestRaw | ConvertFrom-Json
  Check ($manifest.name -eq 'ДокСорт' -and $manifest.short_name -eq 'ДокСорт') 'manifest name/short_name is ДокСорт'
  Check ($manifestRaw -notmatch 'Paperless|paperless') 'manifest has no old brand'

  # 4. Compiled frontend has no old visible brand
  $jsPath = Join-Path $tmp 'main.js'
  $jsResp = Get-CurlText -Url "$base/static/frontend/ru-RU/main.js" -OutFile $jsPath
  $js = $jsResp.Text
  Check ($js -notmatch 'Paperless-ngx') 'ru-RU main.js contains no Paperless-ngx display strings'
  Check ($js -match 'ДокСорт') 'ru-RU main.js contains ДокСорт'
  Check ($js -match '#docsort-help') 'documentation URLs neutralized'
  Check ($js -match '__docsortTour') 'tour service is exposed for the replay button'
  $css = (Get-CurlText -Url "$base/static/frontend/ru-RU/styles.css" -OutFile (Join-Path $tmp 'styles.css')).Text
  Check ($css -match 'DocSort brand overrides') 'brand CSS overrides present'
  Check ($css -match 'brand-copy \.byline') 'byline hidden by CSS'
  Check ($css -match 'accounts/logout') 'logout hidden by CSS'

  # 4b. Document-type badges and legacy UI cleanup shipped in the frontend
  $index = $root.Text
  Check ($index -match 'docsort-type-badge--pending' -and $index -match 'kindOf' -and $index -match 'schedulePoll') 'type-badge runtime snippet injected into root HTML'
  Check ($index -match 'fields=id,document_type' -and $index -match 'PAPERLESS_') 'runtime snippet polls untyped documents and sanitizes legacy tooltips'
  Check ($css -match '\.docsort-type-badge--dogovor' -and $css -match '\.docsort-type-badge--schet' -and $css -match '\.docsort-type-badge--otchet' -and $css -match '\.docsort-type-badge--pending') 'type-badge styles for all three types and pending state in compiled CSS'
  Check ($css -match '#update-checking' -and $css -match '\.btn-whats-new' -and $css -match 'welcome-widget' -and $css -match 'sidebar-item-setting-documentation') 'legacy update/welcome/community/documentation blocks hidden by CSS'
  Check ($js -match 'Шаблоны OCR не добавлены' -and $js -match 'Загрузить файлы' -and $js -match 'Задано извне' -and $js -match 'Шаблоны OCR') 'ru-RU leftovers translated (OCR templates, upload files, set externally)'

  # 5. Regular login page is disabled
  $loginCode = [int](curl.exe -s -o NUL -w "%{http_code}" "$base/accounts/login/")
  Check ($loginCode -eq 302 -or $loginCode -eq 404 -or $loginCode -eq 403) "regular login unavailable (HTTP $loginCode)"

  # 6. Classifier UI port is not exposed on the host
  $portOpen = Test-NetConnection -ComputerName 127.0.0.1 -Port 3000 -InformationLevel Quiet -WarningAction SilentlyContinue
  Check (-not $portOpen) 'classifier port 3000 is closed on host'
} finally {
  Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}

Write-Host ''
if ($failures.Count -gt 0) {
  Write-Host "FAILED: $($failures.Count) check(s)"
  exit 1
}
Write-Host 'All ДокСорт branding/auth checks passed.'
exit 0
