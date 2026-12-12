# Gemmer en OpenRouter-nøgle fra udklipsholderen i .env. Nøglen vises aldrig på skærmen.
param([string]$EnvFile = (Join-Path $PSScriptRoot '.env'))

$utf8 = New-Object System.Text.UTF8Encoding $false
if (-not (Test-Path $EnvFile)) { Copy-Item (Join-Path $PSScriptRoot '.env.example') $EnvFile }

Write-Host ''
Write-Host '1. Lav en ny nøgle på https://openrouter.ai/keys'
Write-Host '2. Tryk på kopiér-knappen ud for nøglen'
while ($true) {
    $null = Read-Host '3. Tryk Enter her, når nøglen er kopieret'
    $found = [regex]::Match([string](Get-Clipboard -Raw), 'sk-or-v1-[0-9a-zA-Z]{20,}')
    if ($found.Success) { break }
    Write-Host 'Jeg kan ikke finde en OpenRouter-nøgle i det, du har kopieret. Den starter med sk-or-v1-. Prøv igen.' -ForegroundColor Yellow
}

$line = 'OPENROUTER_API_KEY=' + $found.Value
$text = [IO.File]::ReadAllText($EnvFile, $utf8)
if ($text -match '(?m)^OPENROUTER_API_KEY=') {
    $text = [regex]::Replace($text, '(?m)^OPENROUTER_API_KEY=[^\r\n]*', $line)
} else {
    $text = $text.TrimEnd() + "`r`n" + $line + "`r`n"
}
[IO.File]::WriteAllText($EnvFile, $text, $utf8)
Set-Clipboard -Value ' '
Write-Host 'Færdig. Nøglen er gemt i .env, og udklipsholderen er tømt.' -ForegroundColor Green
