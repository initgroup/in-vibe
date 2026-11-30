param(
    [ValidateSet('start', 'stop', 'restart')]
    [string]$Action = 'start',
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$page = Join-Path $root 'web\index.html'
$url = 'http://127.0.0.1:8080/'

# Scope the stop signal to this checkout and Windows user.
$user = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $bytes = [Text.Encoding]::UTF8.GetBytes($root.ToUpperInvariant())
    $key = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '')
} finally {
    $sha.Dispose()
}
$signalName = "Local\in-vibe-$user-$key"

function Stop-Web {
    $signal = $null
    if ([Threading.EventWaitHandle]::TryOpenExisting($signalName, [ref]$signal)) {
        try {
            [void]$signal.Set()
        } finally {
            $signal.Dispose()
        }
    }
}

function Write-Page($context) {
    $response = $context.Response
    try {
        if (-not [Net.IPAddress]::IsLoopback($context.Request.RemoteEndPoint.Address)) {
            $response.StatusCode = 403
        } elseif ($context.Request.HttpMethod -notin 'GET', 'HEAD') {
            $response.StatusCode = 405
            $response.Headers['Allow'] = 'GET, HEAD'
        } elseif ($context.Request.Url.AbsolutePath -notin '/', '/index.html') {
            $response.StatusCode = 404
        } else {
            $html = [IO.File]::ReadAllBytes($page)
            $response.ContentType = 'text/html; charset=utf-8'
            $response.Headers['Cache-Control'] = 'no-store'
            $response.ContentLength64 = $html.Length
            if ($context.Request.HttpMethod -eq 'GET') {
                $response.OutputStream.Write($html, 0, $html.Length)
            }
        }
    } finally {
        $response.Close()
    }
}

try {
    if ($Action -ne 'start') {
        Stop-Web
        if ($Action -eq 'stop') {
            exit 0
        }
    }

    if (-not [IO.File]::Exists($page)) {
        throw 'Missing web\index.html. Run from a complete copy of this repository.'
    }

    $deadline = [DateTime]::UtcNow.AddSeconds(5)
    do {
        $created = $false
        $signal = [Threading.EventWaitHandle]::new($false, 'ManualReset', $signalName, [ref]$created)
        if ($created) {
            break
        }
        $signal.Dispose()
        if ($Action -eq 'start' -or [DateTime]::UtcNow -ge $deadline) {
            throw 'This checkout already has a server. Use stop.cmd or open http://127.0.0.1:8080/.'
        }
        Start-Sleep -Milliseconds 100
    } while ($true)

    $listener = [Net.HttpListener]::new()
    try {
        $listener.Prefixes.Add($url)
        $listener.IgnoreWriteExceptions = $true
        try {
            $listener.Start()
        } catch {
            throw "Could not start $url Check port 8080 and run start.cmd again. $($_.Exception.GetBaseException().Message)"
        }

        Write-Host "Open $url (Ctrl+C to stop)"
        if (-not $NoBrowser) {
            Start-Process $url -ErrorAction SilentlyContinue
        }

        while (-not $signal.WaitOne(0)) {
            $request = $listener.GetContextAsync()
            while (-not $request.IsCompleted -and -not $signal.WaitOne(200)) {}
            if ($signal.WaitOne(0)) {
                break
            }
            try {
                Write-Page ($request.GetAwaiter().GetResult())
            } catch {
                Write-Warning $_.Exception.GetBaseException().Message
            }
        }
    } finally {
        $listener.Close()
        $signal.Dispose()
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.GetBaseException().Message)
    exit 1
}
