param(
    [string[]]$Domains = @('postman.com', 'supabase.com', 'vapi.ai'),
    [ValidateRange(1, 20)]
    [int]$MaxPages = 7,
    [switch]$NoOpen
)

$agentPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $agentPython)) {
    Write-Error 'Python environment is missing. Follow the setup steps in HOW_TO_USE.md.'
    exit 2
}

Push-Location -LiteralPath $PSScriptRoot
try {
    & $agentPython -m lead_enrichment @Domains --max-pages $MaxPages --output output.json --report report.html
    $agentExitCode = $LASTEXITCODE
    if (-not $NoOpen -and $agentExitCode -in @(0, 1) -and (Test-Path -LiteralPath 'report.html')) {
        Start-Process -FilePath (Join-Path $PSScriptRoot 'report.html')
    }
} finally {
    Pop-Location
}
exit $agentExitCode
