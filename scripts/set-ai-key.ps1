# Saves the assistant's AI key into .env without showing it on screen.
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\set-ai-key.ps1
# Works with a Google AI Studio key (free tier) or an Anthropic key (paid).
$envFile = Join-Path (Split-Path $PSScriptRoot -Parent) ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "No .env file yet. Run 'python scripts/dev.py up' once first."
    exit 1
}
$secure = Read-Host "Paste your key and press Enter (it stays hidden)" -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
$key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim()
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
if ($key -match '^sk-ant-\S{20,}$') {
    $name = "ANTHROPIC_API_KEY"
} elseif ($key -match '^[A-Za-z0-9_\-\.]{30,}$') {
    $name = "GEMINI_API_KEY"
} else {
    Write-Host "That does not look like a key. Nothing was saved."
    exit 1
}
$lines = @(Get-Content $envFile | Where-Object { $_ -notmatch "^\s*$name=" })
$lines += "$name=$key"
[IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding($false)))
Write-Host "Saved as $name. Now run: python scripts/dev.py up"
