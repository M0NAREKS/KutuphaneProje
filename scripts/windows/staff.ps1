[CmdletBinding()]
param(
    [Parameter(Position=0,Mandatory=$true)]
    [ValidateSet('Install','Start','Stop','Restart','Status','Check','Panel','Firewall')]
    [string]$Action,
    [switch]$Development,
    [switch]$Lan,
    [switch]$DesktopLauncher,
    [string]$StaffUser = 'gorevli',
    [string]$Certificate,
    [string]$PrivateKey,
    [ValidateRange(1,65535)][int]$Port = 8000,
    [string]$GateAddress,
    [switch]$ConfirmFirewall
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $root '.venv-backend\Scripts\python.exe'
function Invoke-Staff([string[]]$Arguments) {
    & $python -m scripts.windows.staff @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Staff command failed (exit $LASTEXITCODE)."
    }
}
function New-Launcher {
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    if (-not $desktop) { throw 'Desktop directory unavailable.' }
    $shortcutPath = Join-Path $desktop 'Smart Library Staff.lnk'
    if (Test-Path $shortcutPath) { return }
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = Join-Path $PSHOME 'powershell.exe'
    $shortcut.Arguments = '-NoProfile -File "' + $PSCommandPath + '" Panel'
    $shortcut.WorkingDirectory = $root
    $shortcut.Save()
}

Push-Location $root
try {
    if ($Action -eq 'Install') {
        if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
            & py -3.12 -m venv .venv-backend
            if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 virtual environment creation failed.' }
        }
        $options = @('install', '--staff-user', $StaffUser, '--port', "$Port")
        if ($Development) { $options += '--development' }
        if ($Lan) { $options += '--lan' }
        if ($Certificate) { $options += @('--certificate', $Certificate) }
        if ($PrivateKey) { $options += @('--private-key', $PrivateKey) }
        Invoke-Staff $options
        if ($DesktopLauncher) { New-Launcher }
    } elseif ($Action -eq 'Firewall') {
        if (-not $ConfirmFirewall) { throw 'Firewall changes require -ConfirmFirewall.' }
        $parsed = $null
        if (-not [Net.IPAddress]::TryParse($GateAddress,[ref]$parsed) -or
            $parsed.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or
            $parsed.ToString() -cne $GateAddress -or [Net.IPAddress]::IsLoopback($parsed) -or
            $parsed.GetAddressBytes()[0] -ge 224 -or $parsed.GetAddressBytes()[0] -eq 0) {
            throw 'Specify a single non-loopback gate IPv4 address.'
        }
        $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
        if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'Run this explicitly authorized firewall operation in elevated PowerShell.'
        }
        $configuration = (Invoke-Staff @('firewall-info')) | ConvertFrom-Json
        $sha = [Security.Cryptography.SHA256]::Create()
        try {
            $fingerprint = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($root))).Replace('-','').Substring(0,16)
        } finally { $sha.Dispose() }
        $rule = "SmartLibraryGate-$fingerprint-$GateAddress-$($configuration.port)"
        $existing = Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue
        if ($existing) {
            $address = $existing | Get-NetFirewallAddressFilter
            $portFilter = $existing | Get-NetFirewallPortFilter
            $application = $existing | Get-NetFirewallApplicationFilter
            if ($existing.Profile -ne 'Private' -or $existing.Enabled -ne 'True' -or
                $existing.Direction -ne 'Inbound' -or $existing.Action -ne 'Allow' -or
                @($address.RemoteAddress).Count -ne 1 -or $address.RemoteAddress -ne $GateAddress -or
                $portFilter.LocalPort -ne "$($configuration.port)" -or $portFilter.Protocol -ne 'TCP' -or
                $application.Program -ne $configuration.program) {
                throw 'Existing firewall rule differs. Review it before proceeding.'
            }
        } else {
            New-NetFirewallRule -Name $rule -DisplayName 'Smart Library gate HTTPS' -Direction Inbound `
                -Action Allow -Profile Private -RemoteAddress $GateAddress -Protocol TCP `
                -LocalPort $configuration.port -Program $configuration.program -EdgeTraversalPolicy Block | Out-Null
        }
        Write-Output "Private-network HTTPS rule: $rule"
    } else {
        if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Run Install first.' }
        if ($Action -eq 'Panel') { Invoke-Staff @('start') }
        Invoke-Staff @($Action.ToLowerInvariant())
    }
} finally { Pop-Location }
