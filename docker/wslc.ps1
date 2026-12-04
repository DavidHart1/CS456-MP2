[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('build', 'up', 'status', 'check', 'test', 'stop', 'restart', 'reset', 'export-ca')]
    [string]$Action,
    [ValidatePattern('^[a-z][a-z0-9-]{0,39}$')]
    [string]$Project = 'secure-task-manager',
    [string]$EnvFile,
    [switch]$ConfirmReset
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$command = Get-Command wslc.exe -ErrorAction SilentlyContinue
if ($command) {
    $Cli = $command.Source
} else {
    $Cli = Join-Path $env:ProgramFiles 'WSL\wslc.exe'
    if (-not (Test-Path -LiteralPath $Cli)) {
        throw 'Native wslc.exe is required (WSL 2.9.3+). Docker Desktop is not a substitute.'
    }
}
$ExplicitEnvFile = $PSBoundParameters.ContainsKey('EnvFile')
if (-not $EnvFile) { $EnvFile = Join-Path $Root '.env' }
$EnvFile = [IO.Path]::GetFullPath($EnvFile)
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $Owner = ([BitConverter]::ToString($sha.ComputeHash(
        [Text.Encoding]::UTF8.GetBytes($Root.ToLowerInvariant())
    ))).Replace('-', '').ToLowerInvariant()
} finally {
    $sha.Dispose()
}
$Label = 'local.stm09.owner'
$Image = "${Project}-web:local"
$Web = "${Project}-web"
$Proxy = "${Project}-caddy"
$Network = "${Project}-private"
$Data = "${Project}-app-data"
$CaData = "${Project}-caddy-data"
$CaConfig = "${Project}-caddy-config"

function Invoke-Wslc {
    param([string[]]$Arguments)
    $output = & $Cli @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "WSLc '$($Arguments[0])' failed (exit $LASTEXITCODE). Inspect this project's logs; do not dump secret-bearing configuration."
    }
    return $output
}

function Get-OwnedResource {
    param([string]$Kind, [string]$Name)
    $arguments = @($Kind, 'list', '--format', 'json')
    if ($Kind -eq 'container') { $arguments += '--all' }
    $found = $false
    foreach ($line in (Invoke-Wslc $arguments)) {
        if (-not $line.Trim()) { continue }
        $entry = $line | ConvertFrom-Json
        if ($entry.Name -eq $Name -or $entry.Names -eq $Name) { $found = $true }
    }
    if (-not $found) { return $null }
    $items = (Invoke-Wslc @($Kind, 'inspect', $Name)) -join "`n" | ConvertFrom-Json
    $resource = @($items)[0]
    $labels = $resource.Labels
    if ($Kind -eq 'container') { $labels = $resource.Config.Labels }
    if (-not $labels -or $labels.$Label -ne $Owner) {
        throw "Refusing to modify $Kind '$Name': ownership does not match this checkout."
    }
    return $resource
}

function Assert-Resource {
    param([string]$Kind, [string]$Name)
    if (-not (Get-OwnedResource $Kind $Name)) {
        Invoke-Wslc @($Kind, 'create', '--label', "$Label=$Owner", $Name) | Out-Null
    }
}

function Stop-Application {
    foreach ($name in @($Proxy, $Web)) {
        if (Get-OwnedResource 'container' $name) {
            Invoke-Wslc @('container', 'remove', '--force', $name) | Out-Null
        }
    }
}

function Wait-Backend {
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        $container = Get-OwnedResource 'container' $Web
        if (-not $container -or -not $container.State.Running) {
            throw 'Backend exited during initialization; startup logs are collected before cleanup.'
        }
        if ($container.State.Health.Status -eq 'healthy') { return }
        Start-Sleep -Seconds 2
    }
    throw "Backend readiness timed out. Run: & '$Cli' logs $Web"
}

function Start-Application {
    if ($ExplicitEnvFile -and -not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) {
        throw 'The specified EnvFile does not exist or is not a file.'
    }
    Stop-Application
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 8443)
    try { $listener.Start() } finally { $listener.Stop() }
    Assert-Resource 'network' $Network
    foreach ($volume in @($Data, $CaData, $CaConfig)) { Assert-Resource 'volume' $volume }
    $created = @()
    try {
        $arguments = @(
            'run', '--detach', '--name', $Web, '--label', "$Label=$Owner",
            '--network', $Network, '--network-alias', 'web',
            '--volume', "${Data}:/data",
            '--env', 'DJANGO_SETTINGS_MODULE=secure_task_manager.container_settings',
            '--health-cmd', 'python /app/docker/healthcheck.py',
            '--health-interval', '2s', '--health-timeout', '5s',
            '--health-start-period', '30s', '--health-retries', '30'
        )
        if (Test-Path -LiteralPath $EnvFile -PathType Leaf) {
            $arguments += @('--volume', "${EnvFile}:/app/.env:ro")
        }
        foreach ($name in @('DJANGO_SECRET_KEY', 'DJANGO_DEMO_PASSWORD')) {
            if ($null -ne [Environment]::GetEnvironmentVariable($name, 'Process')) {
                $arguments += @('--env', $name)
            }
        }
        # Track the name before run so partial native startup is also cleaned up.
        $created += $Web
        Invoke-Wslc ($arguments + $Image) | Out-Null
        Wait-Backend
        $created += $Proxy
        Invoke-Wslc @(
            'run', '--detach', '--name', $Proxy, '--label', "$Label=$Owner",
            '--network', $Network, '--publish', '127.0.0.1:8443:8443',
            '--volume', "${CaData}:/data", '--volume', "${CaConfig}:/config",
            '--volume', "$(Join-Path $Root 'Caddyfile'):/etc/caddy/Caddyfile:ro",
            'caddy:2.11.9'
        ) | Out-Null
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            $proxy = Get-OwnedResource 'container' $Proxy
            if (-not $proxy -or -not $proxy.State.Running) { throw 'Caddy exited during startup.' }
            $socket = [Net.Sockets.TcpClient]::new()
            try {
                $socket.Connect('127.0.0.1', 8443)
                Write-Host 'Started https://localhost:8443 (export and trust the public CA before browsing).'
                return
            } catch [Net.Sockets.SocketException] {
                if ($attempt -eq 29) { throw }
            } finally {
                $socket.Dispose()
            }
            Start-Sleep -Seconds 1
        }
    } catch {
        foreach ($name in $created) {
            if (Get-OwnedResource 'container' $name) {
                Write-Host "Startup logs for owned container $name before removal:"
                Invoke-Wslc @('logs', $name) | Write-Host
                Invoke-Wslc @('container', 'remove', '--force', $name) | Out-Null
            }
        }
        throw
    }
}

switch ($Action) {
    'build' {
        Invoke-Wslc @('build', '--file', (Join-Path $Root 'Dockerfile'), '--tag', $Image, $Root)
    }
    'up' { Start-Application }
    'stop' { Stop-Application }
    'restart' {
        if (-not (Get-OwnedResource 'container' $Web) -or -not (Get-OwnedResource 'container' $Proxy)) {
            throw 'Both project containers must exist for restart; use up after stop.'
        }
        Invoke-Wslc @('restart', $Web) | Out-Null
        Wait-Backend
        Invoke-Wslc @('restart', $Proxy) | Out-Null
    }
    'reset' {
        if (-not $ConfirmReset) { throw 'Reset deletes all project app data. Repeat with -ConfirmReset only on the intended project.' }
        Stop-Application
        if (Get-OwnedResource 'volume' $Data) {
            Invoke-Wslc @('volume', 'remove', $Data) | Out-Null
        }
        Start-Application
    }
    'status' {
        foreach ($name in @($Web, $Proxy)) {
            $container = Get-OwnedResource 'container' $name
            if ($container) {
                [pscustomobject]@{
                    Name = $name
                    Status = $container.State.Status
                    Health = $container.State.Health.Status
                    Ports = $container.Ports | ConvertTo-Json -Compress
                }
            } else {
                Write-Host "$name is absent."
            }
        }
    }
    'export-ca' {
        if (-not (Get-OwnedResource 'container' $Proxy)) { throw 'Start Caddy before exporting its public CA.' }
        $directory = Join-Path $Root '.local-certs'
        New-Item -ItemType Directory -Force -Path $directory | Out-Null
        $target = Join-Path $directory "$Project-wslc-root.crt"
        Invoke-Wslc @('cp', "${Proxy}:/data/caddy/pki/authorities/local/root.crt", $target) | Out-Null
        Write-Host "Public CA exported to $target"
    }
    { $_ -in @('check', 'test') } {
        Wait-Backend
        if ($Action -eq 'test') {
            Invoke-Wslc @(
                'exec', $Web, 'python', 'manage.py', 'test', 'tasks', '-v', '2',
                '--settings=secure_task_manager.settings'
            )
        } else {
            Invoke-Wslc @('exec', $Web, 'python', 'manage.py', 'check')
            Invoke-Wslc @('exec', $Web, 'python', 'manage.py', 'makemigrations', '--check', '--dry-run')
        }
    }
}
