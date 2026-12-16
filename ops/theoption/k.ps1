# Demo API key only (hidden input, saved to this Windows user). Usage: irm <raw>/ops/theoption/k.ps1 | iex
$s = Read-Host "API key (demo)" -AsSecureString
$k = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)).Trim()
if (-not $k) { Write-Host "empty - nothing saved" -ForegroundColor Yellow } else { [Environment]::SetEnvironmentVariable("THEOPTION_API_KEY", $k, "User"); Write-Host "Demo key: saved" -ForegroundColor Green }
$k = $null
