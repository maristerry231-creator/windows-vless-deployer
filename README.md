# Windows VLESS Deployer for Codex

A reusable Codex plugin that deploys a fixed personal VLESS endpoint on a Windows 10/11 home computer:

`VLESS client -> Tailscale Funnel public TLS -> local WebSocket -> Xray -> home internet`

It is designed for travelers who need to use their own home internet connection while away. Each computer receives a unique UUID, random WebSocket path, and fixed `*.ts.net` hostname. The workflow does not require router port forwarding or a publicly reachable home IP.

## What it automates

- Downloads the latest stable Xray Windows x64 release from the official XTLS GitHub repository.
- Verifies the official SHA-256 digest.
- Installs Xray under `C:\ProgramData\Xray`.
- Creates a SYSTEM startup task with automatic restart.
- Installs only an Authenticode-verified official Tailscale client.
- Guides the user through Tailscale login and one-time Funnel approval.
- Validates public DNS through Google DoH.
- Forces a real VLESS + TLS + WebSocket test through a public Funnel edge.
- Verifies that the proxied public IP matches the Windows computer's direct public IP.
- Produces a v2rayNG and Shadowrocket compatible `vless://` URL only after all tests pass.

## Install with Codex

On a new computer, ask Codex:

> Install the `deploy-windows-vless` skill from `https://github.com/maristerry231-creator/windows-vless-deployer`, then use it to deploy a unique fixed VLESS node on this Windows computer.

Restart Codex if the newly installed skill does not appear immediately. Then invoke `$deploy-windows-vless`.

## Requirements

- Windows 10 or Windows 11, 64-bit
- Administrator/UAC access
- A Tailscale account with Funnel available
- A computer that remains powered on and connected while the node is in use
- Manual browser approval for Tailscale login and first-time Funnel enablement

## Security and privacy

- Use this only on computers and networks you own or are authorized to administer.
- The generated UUID and WebSocket path are credentials. Never publish `deployment.json`, an Xray `config.json`, or a generated `vless://` URL.
- Xray listens only on `127.0.0.1`; Funnel provides public TLS.
- No self-signed certificate or `allowInsecure` option is required.
- Disable Tailscale key expiry for a trusted always-on computer, and keep Windows, Xray, and Tailscale updated.

This repository contains no working node, account credential, UUID, personal domain, or IP address.

## Legal

This project is for lawful remote access to a network you own or are authorized to use. Users are responsible for complying with applicable laws, service terms, workplace rules, and local network policies.

## License

MIT
