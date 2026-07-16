[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$DnsName,
    [string]$DeploymentFile = 'C:\ProgramData\Xray\deployment.json',
    [string]$XrayExe = 'C:\ProgramData\Xray\xray.exe',
    [int]$SocksPort = 10809
)

$ErrorActionPreference = 'Stop'
$DnsName = $DnsName.TrimEnd('.')
$deployment = Get-Content -LiteralPath $DeploymentFile -Raw | ConvertFrom-Json
$doh = Invoke-RestMethod -Uri ('https://dns.google/resolve?name=' + [uri]::EscapeDataString($DnsName) + '&type=A')
$publicA = @($doh.Answer | Where-Object type -eq 1 | ForEach-Object data)
if ($doh.Status -ne 0 -or -not $publicA) { throw 'Google DoH has not published a public A record.' }
$edge = $publicA[0]
if ($edge -match '^(127\.|10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.|100\.)') { throw 'Resolved address is not an acceptable public Funnel edge.' }

$temp = Join-Path $env:TEMP ('codex-vless-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
$cfgPath = Join-Path $temp 'client.json'
$outLog = Join-Path $temp 'stdout.log'
$errLog = Join-Path $temp 'stderr.log'
$cfg = [ordered]@{
    log = @{ loglevel = 'info' }
    dns = @{ hosts = @{ $DnsName = $edge }; servers = @('8.8.8.8') }
    inbounds = @(@{ listen='127.0.0.1'; port=$SocksPort; protocol='socks'; settings=@{ udp=$false } })
    outbounds = @(@{
        protocol='vless'
        settings=@{ vnext=@(@{ address=$DnsName; port=443; users=@(@{ id=$deployment.uuid; encryption='none' }) }) }
        streamSettings=@{
            network='ws'; security='tls'
            tlsSettings=@{ serverName=$DnsName; allowInsecure=$false }
            wsSettings=@{ path=$deployment.path; headers=@{ Host=$DnsName } }
            sockopt=@{ domainStrategy='UseIPv4' }
        }
    })
}
[IO.File]::WriteAllText($cfgPath, ($cfg | ConvertTo-Json -Depth 15), (New-Object Text.UTF8Encoding($false)))
$xray = Start-Process -FilePath $XrayExe -ArgumentList @('run','-config',$cfgPath) -RedirectStandardOutput $outLog -RedirectStandardError $errLog -WindowStyle Hidden -PassThru
try {
    Start-Sleep -Seconds 3
    if (-not (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $SocksPort -State Listen -ErrorAction SilentlyContinue)) { throw 'Temporary SOCKS client did not start.' }
    $proxied = (curl.exe --silent --show-error --max-time 30 --socks5-hostname "127.0.0.1:$SocksPort" 'https://api.ipify.org?format=json' | ConvertFrom-Json).ip
    $download = Start-Process -FilePath "$env:SystemRoot\System32\curl.exe" -ArgumentList @('--silent','--max-time','20','--limit-rate','200k','--socks5-hostname',"127.0.0.1:$SocksPort",'-o','NUL','https://speed.cloudflare.com/__down?bytes=5000000') -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 3
    $observed = @(Get-NetTCPConnection -OwningProcess $xray.Id -RemotePort 443 -State Established -ErrorAction SilentlyContinue | Select-Object -ExpandProperty RemoteAddress -Unique)
    Stop-Process -Id $download.Id -Force -ErrorAction SilentlyContinue
    $direct = (Invoke-RestMethod -Uri 'https://api.ipify.org?format=json').ip
    $result = [pscustomobject]@{ dnsName=$DnsName; publicA=$publicA; forcedEdge=$edge; observedRemote443=$observed; connectedToPublicEdge=($observed -contains $edge); proxiedPublicIP=$proxied; directPublicIP=$direct; exitMatches=($proxied -eq $direct) }
    if (-not $result.connectedToPublicEdge -or -not $result.exitMatches) { throw ('Public validation failed: ' + ($result | ConvertTo-Json -Compress)) }
    $result
}
finally {
    Stop-Process -Id $xray.Id -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
}
