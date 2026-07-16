---
name: deploy-windows-vless
description: Deploy, repair, or verify a fixed VLESS node on a Windows 10/11 computer using Xray VLESS over local WebSocket and Tailscale Funnel public TLS. Use when a user wants a repeatable v2rayNG or Shadowrocket node on a new Windows PC or broadband connection, wants to migrate the setup to another PC, or needs to diagnose this deployment.
---

# Deploy Windows VLESS

Deploy one independent node per computer. Generate new credentials; never copy another machine's UUID, WebSocket path, hostname, or configuration.

## Workflow

1. Confirm Windows 10/11 x64 and an elevated administrator token. Explain that UAC approval is required. Record the direct public IPv4 without assuming it is reachable inbound.
2. Run `scripts/Install-Xray.ps1` from an elevated PowerShell process. If local policy blocks `.ps1`, launch it with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <script>` so the override applies only to that process; never weaken global policy. The script downloads the latest stable Xray Windows x64 release from XTLS GitHub, verifies the release SHA-256, installs to `C:\ProgramData\Xray`, generates an independent UUID and random path, validates the configuration, and registers the SYSTEM startup task.
3. Download Tailscale only from `https://pkgs.tailscale.com/stable/tailscale-setup-latest.exe`. Require a valid Authenticode signature whose signer is Tailscale Inc. before silent installation.
4. Set a unique hostname with `tailscale set --hostname=<unique-name>`, then run `tailscale up --hostname=<unique-name>`. Open the returned `https://login.tailscale.com/...` URL and pause for the user to authenticate.
5. Read `tailscale status --json`. Require `BackendState=Running`, `Self.Online=true`, and a nonempty `Self.DNSName` ending in `.ts.net`.
6. Run `tailscale funnel --bg --yes 10000`. If it waits, capture stdout. Open the returned `/f/funnel?...` URL and pause for user approval. Run the command again and require `tailscale funnel status --json` to show HTTPS 443, proxy `http://127.0.0.1:10000`, and `AllowFunnel=true`.
7. Query Google DoH (`https://dns.google/resolve`) for public A and AAAA records. Do not accept only MagicDNS, a `100.x` address, the Tailscale ULA, or localhost.
8. Run `scripts/Test-PublicVless.ps1 -DnsName <name>`. Require a real VLESS+TLS+WebSocket proxy request, a connection to a public Funnel edge, and a proxied exit IP equal to the machine's direct public IP.
9. Only after all checks pass, create a `vless://` URL compatible with v2rayNG and Shadowrocket. Use port 443, `security=tls`, `type=ws`, SNI and Host equal to the fixed `.ts.net` name, the generated path, and no `allowInsecure` requirement.
10. Save the URL, manual parameters, public DNS results, test results, and maintenance notes in the task `outputs` folder. Never expose a link after only a local test.
11. Remind the user to disable key expiry for the device from the Tailscale Machines page.

## Guardrails

- Keep Xray bound only to `127.0.0.1:10000`; do not open Windows Firewall or router inbound ports for this design.
- Use Funnel public TLS; do not create a self-signed certificate.
- Force the Xray freedom outbound to `UseIPv4`.
- Do not use temporary tunnel domains as the final node.
- Treat UUID and WebSocket path as credentials. Do not commit generated deployment files or final links to a shared repository.
- Do not claim success when public DNS, handshake, proxied internet access, or exit-IP matching fails. Continue diagnosis using `references/troubleshooting.md`.

## Bundled scripts

- `scripts/Install-Xray.ps1`: deterministic Xray installation and startup-task setup.
- `scripts/Test-PublicVless.ps1`: external DNS and public-edge end-to-end validation.
- Read `references/troubleshooting.md` only when deployment or validation fails.
