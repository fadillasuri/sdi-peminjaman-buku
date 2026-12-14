# Pemakaian: .\scripts\smoke_test.ps1 -BaseUrl http://localhost:8001 -ExpectedVersion 1.0.0
param(
  [Parameter(Mandatory = $true)][string]$BaseUrl,
  [Parameter(Mandatory = $true)][string]$ExpectedVersion
)
$ErrorActionPreference = "Stop"

$v = Invoke-RestMethod "$BaseUrl/version"
if ($v.version -ne $ExpectedVersion) { throw "FAIL versi: dapat $($v.version), harap $ExpectedVersion" }
Invoke-RestMethod "$BaseUrl/ready" | Out-Null

$body = @{ book_id = 1; borrower = "smoke-test" } | ConvertTo-Json
$loan = Invoke-RestMethod -Method Post -Uri "$BaseUrl/loans" -ContentType "application/json" -Body $body
Invoke-RestMethod -Method Post -Uri "$BaseUrl/loans/$($loan.id)/return" -ContentType "application/json" -Body "{}" | Out-Null
Write-Host "SMOKE OK: versi $($v.version) commit $($v.commit) env $($v.environment), transaksi #$($loan.id) dipinjam lalu dikembalikan"
