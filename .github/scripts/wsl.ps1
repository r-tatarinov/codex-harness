$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$payload = (Get-ChildItem native-dist/*.pyz | Select-Object -First 1).FullName
$plan = Join-Path $env:TEMP 'harness-install-plan-wsl.json'
$python = (Get-Content wsl-python.txt -Raw).Trim()
$script = (wsl.exe --exec wslpath -u (Join-Path $PWD '.github/scripts/wsl.py')).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Cannot locate WSL smoke script' }
$options = @{ Payload=$payload; Plan=$plan; Python=$python; Port=17865 }
try {
    & ./installers/wsl-setup.ps1 @options -Preview
    & ./installers/wsl-setup.ps1 @options
    $state = wsl.exe --exec $python -I $script
    if ($LASTEXITCODE -ne 0) { throw 'WSL activation preparation failed' }
    $state = ($state -join "`n") | ConvertFrom-Json
    $token = ([uri]$state.url).Fragment.Split('=')[1]
    $headers = @{ Origin='http://127.0.0.1:17865'; 'X-Harness'='1' }
    Invoke-RestMethod 'http://127.0.0.1:17865/session' -Method Post -Headers $headers -ContentType 'application/json' -Body (@{token=$token} | ConvertTo-Json) -SessionVariable browser | Out-Null
    wsl.exe --terminate $state.distribution
    if ($LASTEXITCODE -ne 0) { throw 'Cannot stop WSL for the cold-start check' }
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($state.shortcut)
    if ($shortcut.Arguments -cne $state.arguments) { throw 'Windows shortcut arguments were changed or truncated' }
    $launch = Start-Process -FilePath $shortcut.TargetPath -ArgumentList $shortcut.Arguments -RedirectStandardOutput ($plan + '.startup.out') -RedirectStandardError ($plan + '.startup.err') -PassThru
    $deadline = (Get-Date).AddSeconds(60)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        try {
            $page = Invoke-WebRequest 'http://127.0.0.1:17865/' -UseBasicParsing -TimeoutSec 3
            if ($page.StatusCode -eq 200 -and $page.Content.Contains('Codex Harness')) { $ready=$true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (!$ready) { throw 'Windows could not open the original PWA origin after cold WSL startup' }
    $manifest = Invoke-RestMethod 'http://127.0.0.1:17865/manifest.webmanifest'
    if ($manifest.name -ne 'Codex Harness') { throw 'Unexpected PWA manifest' }
    $session = Invoke-RestMethod 'http://127.0.0.1:17865/session' -Headers $headers -WebSession $browser
    if ($session.version -ne $state.version) { throw 'The existing browser session did not reconnect to the updated backend' }
    wsl.exe --exec $python -I $script --verify
    if ($LASTEXITCODE -ne 0) { throw 'The activation listener did not load the Linux user environment' }
    Write-Output 'WSL installer, pip-free upgrade, Windows startup shortcut and original cold PWA origin passed'
} finally {
    foreach ($log in @($plan + '.startup.out', $plan + '.startup.err')) {
        if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 80 }
    }
    if ($launch -and $launch.HasExited) { Write-Output "Windows launcher exit code: $($launch.ExitCode)" }
    if ($state) {
        foreach ($log in @($state.output, $state.errors)) {
            if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 80 }
        }
    }
    if ($script) {
        wsl.exe --exec $python -I $script --logs
        wsl.exe --exec $python -I $script --cleanup
    }
    Remove-Item -LiteralPath $plan -ErrorAction SilentlyContinue
}
