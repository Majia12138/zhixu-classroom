# Local staging only. No CloudBase API calls or subscriptions.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9-]{1,62}$')][string]$EnvId,
    [ValidatePattern('^https://[a-z0-9.-]+$')][string]$Origin,
    [switch]$Show
)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$dir = Join-Path $root 'test-results/cn-release'
$data = Join-Path $root 'data'
$file = Join-Path $data ("cloudbase-" + $EnvId + ".xml")
$ids = @('admin', 'T1001') + @(2026001..2026006 | ForEach-Object { [string]$_ })
if ($Show) {
    $codes = Import-Clixml -LiteralPath $file
    foreach ($id in $ids) {
        Write-Host ('{0,-12} {1}' -f $id, [Net.NetworkCredential]::new('', $codes[$id]).Password)
    }
    return
}
if (!$Origin -or !([uri]$Origin).IsAbsoluteUri -or !([uri]$Origin).IsDefaultPort) {
    throw 'Supply the HTTPS gateway origin without a trailing slash.'
}
if (!(Test-Path -LiteralPath (Join-Path $dir 'functions/zhixu/index.js'))) {
    throw 'Build the CloudBase package first.'
}
if (!(Test-Path -LiteralPath $file)) {
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    $codes = @{}
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        foreach ($id in $ids) {
            $bytes = [byte[]]::new(16)
            $rng.GetBytes($bytes)
            $hex = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
            $codes[$id] = ConvertTo-SecureString $hex -AsPlainText -Force
        }
        $codes | Export-Clixml -LiteralPath $file -NoClobber
    } finally { $rng.Dispose() }
}
$codes = Import-Clixml -LiteralPath $file
$hashes = @{}
$sha = [Security.Cryptography.SHA256]::Create()
try {
    foreach ($id in $ids) {
        $code = [Net.NetworkCredential]::new('', $codes[$id]).Password
        if ($code -cnotmatch '^[a-f0-9]{32}$') { throw 'Invalid activation data' }
        $hash = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($code))
        $hashes[$id] = [BitConverter]::ToString($hash).Replace('-', '').ToLowerInvariant()
    }
} finally { $sha.Dispose() }
$config = @{
    envId = $EnvId
    functionRoot = './functions'
    functions = @(@{
        name = 'zhixu'
        type = 'HTTP'
        runtime = 'Nodejs24.11'
        handler = 'index.main'
        timeout = 3
        memorySize = 1024
        installDependency = $false
        envVariables = @{
            ZHIXU_ORIGIN = $Origin
            ZHIXU_ACTIVATION_B64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($hashes | ConvertTo-Json -Compress)))
        }
    })
}
if ($env:ZHIXU_SERVER_SECRET) {
    $config.functions[0].envVariables['CLOUDBASE_APIKEY'] = '{{env.ZHIXU_SERVER_SECRET}}'
}
$path = Join-Path $dir 'cloudbaserc.json'
[IO.File]::WriteAllText($path, ($config | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
Write-Host 'Local configuration ready. No resources created.'
