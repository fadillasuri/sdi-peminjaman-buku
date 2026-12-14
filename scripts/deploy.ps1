# Deploy satu image (diacu dengan digest) ke staging atau production demo.
# Dipakai oleh workflow Deploy dan bisa dijalankan manual untuk pemulihan.
param(
  [Parameter(Mandatory = $true)][ValidateSet("staging", "production")][string]$Target,
  [Parameter(Mandatory = $true)][string]$Image,
  [Parameter(Mandatory = $true)][string]$ExpectedVersion,
  [string]$EnvDir = "C:\perpus-deploy"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$compose = Join-Path $repoRoot "compose.yml"

if ($Target -eq "staging") {
  $project = "perpus-staging"
  $envFile = Join-Path $EnvDir ".env.staging"
} else {
  $project = "perpus-prod"
  $envFile = Join-Path $EnvDir ".env.prod"
}
$lastGood = Join-Path $EnvDir ("last-good-" + $Target + ".txt")

if (-not (Test-Path $envFile)) { throw "File env tidak ditemukan: $envFile" }
$portLine = Select-String -Path $envFile -Pattern '^HOST_PORT=(\d+)\s*$'
if (-not $portLine) { throw "HOST_PORT tidak ada di $envFile" }
$baseUrl = "http://localhost:" + $portLine.Matches[0].Groups[1].Value

function Invoke-Deploy([string]$Img) {
  Write-Host "==> Menarik image $Img"
  docker pull $Img
  if ($LASTEXITCODE -ne 0) { throw "docker pull gagal" }

  # Variabel shell mengalahkan nilai APP_IMAGE di file env
  $env:APP_IMAGE = $Img
  $sw = [System.Diagnostics.Stopwatch]::StartNew()
  Write-Host "==> Memperbarui $project (strategi recreate)"
  docker compose -p $project --env-file $envFile -f $compose up -d --remove-orphans
  if ($LASTEXITCODE -ne 0) { throw "docker compose up gagal" }

  $ready = $false
  while ($sw.Elapsed.TotalSeconds -lt 90) {
    try {
      Invoke-RestMethod "$baseUrl/ready" -TimeoutSec 2 | Out-Null
      $ready = $true
      break
    } catch {
      Start-Sleep -Milliseconds 500
    }
  }
  $sw.Stop()
  if (-not $ready) { throw "Layanan tidak siap dalam 90 detik" }
  Write-Host ("==> Durasi dari mulai update sampai /ready: {0:N1} detik (recreate)" -f $sw.Elapsed.TotalSeconds)
}

function Test-Release([string]$Img, [string]$Version) {
  docker compose -p $project --env-file $envFile -f $compose ps
  $cid = docker compose -p $project --env-file $envFile -f $compose ps -q app
  $running = docker inspect --format "{{.Config.Image}}" $cid
  Write-Host "==> Image yang berjalan: $running"
  if ($running -ne $Img) { throw "Image berjalan ($running) tidak sama dengan yang diminta ($Img)" }
  & (Join-Path $PSScriptRoot "smoke_test.ps1") -BaseUrl $baseUrl -ExpectedVersion $Version
}

# Versi terakhir yang baik: dari catatan deploy sebelumnya, atau dari container yang sedang berjalan
$previous = $null
if (Test-Path $lastGood) {
  $previous = (Get-Content $lastGood -Raw).Trim().Split("|")
} else {
  try {
    $cid = docker compose -p $project --env-file $envFile -f $compose ps -q app
    $img = docker inspect --format "{{.Config.Image}}" $cid
    $ver = (Invoke-RestMethod "$baseUrl/version" -TimeoutSec 3).version
    if ($img -and $ver) { $previous = @($img, $ver) }
  } catch {
    $previous = $null
  }
}
if ($previous) { Write-Host "==> Versi sebelumnya yang baik: $($previous[0]) ($($previous[1]))" }

try {
  Invoke-Deploy $Image
  Test-Release $Image $ExpectedVersion
  Set-Content -Path $lastGood -Value "$Image|$ExpectedVersion" -Encoding ascii
  Write-Host "DEPLOY OK: $Target menjalankan $Image"
  exit 0
} catch {
  Write-Host "DEPLOY GAGAL di ${Target}: $($_.Exception.Message)"
  if ($previous) {
    Write-Host "==> Rollback otomatis ke versi terakhir yang baik: $($previous[0])"
    try {
      Invoke-Deploy $previous[0]
      Test-Release $previous[0] $previous[1]
      Write-Host "ROLLBACK OK: $Target kembali ke $($previous[0])"
    } catch {
      Write-Host "ROLLBACK GAGAL: $($_.Exception.Message)"
    }
  } else {
    Write-Host "Tidak ada versi baik sebelumnya yang tercatat; rollback otomatis dilewati."
  }
  exit 1
}
