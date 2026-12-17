param(
    [Parameter(Mandatory=$true)][string]$Payload,
    [Parameter(Mandatory=$true)][string]$Plan,
    [string]$Distribution,
    [string]$Python = 'python3',
    [switch]$Preview,
    [switch]$Frontend,
    [int]$Port
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$wsl = "$env:SystemRoot\System32\wsl.exe"
if (Test-Path "$env:SystemRoot\Sysnative\wsl.exe") {
    $wsl = "$env:SystemRoot\Sysnative\wsl.exe"
}
$scope = @()
if ($Distribution) { $scope += @('--distribution', $Distribution) }
function Invoke-Linux([string[]]$Arguments) {
    $output = & $wsl @scope --exec @Arguments
    if ($LASTEXITCODE -ne 0) { throw "WSL command failed ($LASTEXITCODE): $($Arguments[0])" }
    return ($output -join "`n")
}
$linuxPayload = (Invoke-Linux -Arguments @('wslpath', '-u', $Payload)).Trim()
$receipt = "$Plan.wsl-path"
if ($Preview) {
    if (Test-Path -LiteralPath $receipt) {
        $previous = [IO.File]::ReadAllText($receipt).Trim()
        if ($previous -match '^/tmp/harness-install-plan\.[a-zA-Z0-9]+\.json$') {
            Invoke-Linux -Arguments @('rm', '--', $previous) | Out-Null
        }
    }
    $linuxPlan = (Invoke-Linux -Arguments @('mktemp', '/tmp/harness-install-plan.XXXXXXXX.json')).Trim()
    [IO.File]::WriteAllText($receipt, $linuxPlan)
} else {
    $linuxPlan = [IO.File]::ReadAllText($receipt).Trim()
    if ($linuxPlan -notmatch '^/tmp/harness-install-plan\.[a-zA-Z0-9]+\.json$') {
        throw 'Invalid WSL update plan path'
    }
    $original = Invoke-Linux -Arguments @('cat', '--', $linuxPlan)
    if ($original.Trim() -cne [IO.File]::ReadAllText($Plan).Trim()) {
        throw 'The WSL update plan changed. Review it again.'
    }
}
$arguments = @($Python, '-I', $linuxPayload)
if ($Python -ne 'python3') { $arguments += @('--python', $Python) }
if ($Frontend) { $arguments += '--frontend-tools' }
if ($Port) { $arguments += @('--port', "$Port") }
if ($Preview) {
    Invoke-Linux -Arguments ($arguments + @('--preview', '--plan-output', $linuxPlan)) | Out-Null
    $content = Invoke-Linux -Arguments @('cat', '--', $linuxPlan)
    [IO.File]::WriteAllText($Plan, $content, [Text.UTF8Encoding]::new($false))
} else {
    Invoke-Linux -Arguments ($arguments + @('--yes', '--approve-plan', $linuxPlan)) | Write-Output
    Invoke-Linux -Arguments @('rm', '--', $linuxPlan) | Out-Null
    Remove-Item -LiteralPath $receipt
}
