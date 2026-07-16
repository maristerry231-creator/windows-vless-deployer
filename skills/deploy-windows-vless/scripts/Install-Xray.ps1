[CmdletBinding()]
param(
    [string]$InstallDir = 'C:\ProgramData\Xray',
    [int]$Port = 10000,
    [string]$TaskName = 'Xray VLESS Service'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { throw 'Run this script from an elevated administrator process.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'This skill supports 64-bit Windows only.' }

$release = Invoke-RestMethod -Uri 'https://api.github.com/repos/XTLS/Xray-core/releases/latest' -Headers @{ 'User-Agent' = 'Codex-Windows-VLESS-Skill' }
$asset = $release.assets | Where-Object name -eq 'Xray-windows-64.zip' | Select-Object -First 1
$digestAsset = $release.assets | Where-Object name -eq 'Xray-windows-64.zip.dgst' | Select-Object -First 1
if (-not $asset -or -not $digestAsset) { throw 'Official Windows x64 release assets were not found.' }

$temp = Join-Path $env:TEMP ('codex-vless-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    $zip = Join-Path $temp $asset.name
    $digest = "$zip.dgst"
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip
    Invoke-WebRequest -Uri $digestAsset.browser_download_url -OutFile $digest
    $expected = ((Get-Content $digest | Where-Object { $_ -match '^SHA2-256=' }) -split '=')[1].Trim().ToLowerInvariant()
    $actual = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLowerInvariant()
    if (-not $expected -or $actual -ne $expected) { throw 'Official Xray SHA-256 verification failed.' }

    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    Expand-Archive -LiteralPath $zip -DestinationPath $InstallDir -Force

    $uuid = [guid]::NewGuid().ToString()
    $random = New-Object byte[] 18
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($random)
    $wsPath = '/' + [Convert]::ToBase64String($random).TrimEnd('=').Replace('+','-').Replace('/','_')
    $config = [ordered]@{
        log = @{ loglevel = 'warning'; access = "$InstallDir\access.log"; error = "$InstallDir\error.log" }
        inbounds = @(@{
            listen = '127.0.0.1'; port = $Port; protocol = 'vless'
            settings = @{ clients = @(@{ id = $uuid; email = 'local-vless' }); decryption = 'none' }
            streamSettings = @{ network = 'ws'; security = 'none'; wsSettings = @{ path = $wsPath } }
        })
        outbounds = @(
            @{ protocol = 'freedom'; settings = @{ domainStrategy = 'UseIPv4' }; tag = 'direct' },
            @{ protocol = 'blackhole'; tag = 'blocked' }
        )
    }
    $utf8NoBom = New-Object Text.UTF8Encoding($false)
    [IO.File]::WriteAllText("$InstallDir\config.json", ($config | ConvertTo-Json -Depth 12), $utf8NoBom)
    & "$InstallDir\xray.exe" run -test -config "$InstallDir\config.json"
    if ($LASTEXITCODE -ne 0) { throw 'Xray rejected the generated configuration.' }

    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    $action = New-ScheduledTaskAction -Execute "$InstallDir\xray.exe" -Argument "run -config `"$InstallDir\config.json`"" -WorkingDirectory $InstallDir
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings | Out-Null
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 3
    $listening = [bool](Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    if (-not $listening) { throw 'Xray task started but the loopback port is not listening.' }

    $result = [ordered]@{ version = $release.tag_name; sha256 = $actual; uuid = $uuid; path = $wsPath; port = $Port; installedAt = (Get-Date).ToString('o') }
    [IO.File]::WriteAllText("$InstallDir\deployment.json", ($result | ConvertTo-Json), $utf8NoBom)
    [pscustomobject]$result
}
finally {
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
}
