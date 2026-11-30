# Generates the promo-video voice lines with Azure Speech. The key is read from a local file and never printed.
param([string]$KeyFile = 'F:\Codex\azure-speech.txt', [string]$Region = 'canadacentral', [string]$Out = '')
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Out) { $Out = Join-Path $here 'voice' }
$cfg = Get-Content -Raw -Encoding UTF8 (Join-Path $here 'lines.json') | ConvertFrom-Json
# the key file may hold just the key, or lines like KEY=..., key1: ...; take the first 32+ char token
$raw = Get-Content -Raw $KeyFile
$m = [regex]::Match($raw, '[A-Za-z0-9]{32,}')
if (-not $m.Success) { throw 'No key found in the key file' }
$headers = @{ 'Ocp-Apim-Subscription-Key' = $m.Value; 'X-Microsoft-OutputFormat' = 'audio-48khz-192kbitrate-mono-mp3'; 'User-Agent' = 'MultiCapturePromo' }
$uri = "https://$Region.tts.speech.microsoft.com/cognitiveservices/v1"
$tag = @{ zh = 'zh-CN'; en = 'en-US'; fr = 'fr-FR' }
New-Item -ItemType Directory -Force $Out | Out-Null
$n = 0
foreach ($sid in $cfg.lines.PSObject.Properties.Name) {
    foreach ($lang in 'zh', 'en', 'fr') {
        $text = [Security.SecurityElement]::Escape($cfg.lines.$sid.$lang)
        $ssml = "<speak version='1.0' xml:lang='$($tag[$lang])'><voice name='$($cfg.voices.$lang)'>$text</voice></speak>"
        Invoke-WebRequest -Uri $uri -Method Post -Headers $headers -ContentType 'application/ssml+xml; charset=utf-8' `
            -Body ([Text.Encoding]::UTF8.GetBytes($ssml)) -OutFile (Join-Path $Out "$lang`_$sid.mp3") -UseBasicParsing
        $n++
    }
}
Write-Host "OK: $n files in $Out"
