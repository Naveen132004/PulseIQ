# Saves the Gmail address that sends PulseIQ's codes into .env, without showing the password.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\set-email.ps1
# First create an app password at https://myaccount.google.com/apppasswords (it needs 2-Step
# Verification). It is not your normal Google password.
$envFile = Join-Path (Split-Path $PSScriptRoot -Parent) ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "No .env file yet. Run 'python scripts/dev.py up' once first."
    exit 1
}
$address = (Read-Host "Gmail address that will send the codes").Trim()
if ($address -notmatch '^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$') {
    Write-Host "That does not look like an email address. Nothing was saved."
    exit 1
}
Write-Host "Now the app password from https://myaccount.google.com/apppasswords"
Write-Host "It is 16 small letters, like: abcd efgh ijkl mnop. Not your normal Google password."
while ($true) {
    $secure = Read-Host "Paste it and press Enter (it stays hidden; Enter alone stops)" -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) -replace '\s', ''
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    if (-not $password) {
        Write-Host "Stopped. Nothing was saved."
        exit 1
    }
    if ($password -cmatch '^[a-z]{16}$') { break }
    Write-Host "That is not an app password: it must be 16 small letters, no numbers or signs. Try again."
}
$lines = @(Get-Content $envFile | Where-Object { $_ -notmatch '^\s*(SMTP_\w+|MAIL_FROM)=' })
$lines += "SMTP_HOST=smtp.gmail.com", "SMTP_PORT=587", "SMTP_USERNAME=$address"
$lines += "SMTP_PASSWORD=$password", "MAIL_FROM=PulseIQ <$address>"
[IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding($false)))
Write-Host "Saved. Now run these two commands:"
Write-Host "  python scripts/dev.py up"
Write-Host "  python scripts/dev.py mail $address"
