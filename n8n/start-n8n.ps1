# Starts n8n on Windows and hands it the two keys as environment variables of this one process,
# so no key is typed into n8n or saved in the workflow.
#
#   pwsh -File n8n/start-n8n.ps1          with your own keys
#   pwsh -File n8n/start-n8n.ps1 -Demo    with the pretend servers of "uv run demo --n8n". No keys, no costs
param([switch]$Demo)
$ErrorActionPreference = 'Stop'

function Get-Setting($name) {
    $file = Join-Path $PSScriptRoot '..\.env'
    $line = if (Test-Path $file) { Get-Content $file | Where-Object { $_ -match "^\s*$name\s*=" } | Select-Object -First 1 }
    $value = if ($line) { ($line -split '=', 2)[1].Trim().Trim('"').Trim("'") }
    if (-not $value) { $value = [Environment]::GetEnvironmentVariable($name) }
    if (-not $value) { throw "Please set $name in .env first." }
    $value
}

if ($Demo) {
    $env:ANTHROPIC_API_KEY = 'demo'
    $env:SEARCH_SERVER_KEY = 'demo'
    $env:ANTHROPIC_BASE_URL = 'http://127.0.0.1:8792'
} else {
    $env:ANTHROPIC_API_KEY = Get-Setting 'ANTHROPIC_API_KEY'
    $env:SEARCH_SERVER_KEY = Get-Setting 'SEARCH_SERVER_KEY'
}

# n8n 2 hides environment variables from its workflows unless this is off. Fine for an n8n that only you use.
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE = 'false'

npx --yes n8n start
