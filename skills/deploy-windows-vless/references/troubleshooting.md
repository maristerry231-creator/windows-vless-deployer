# Troubleshooting

## Xray rejects JSON at character 1

Windows PowerShell 5.1 may write a UTF-8 BOM. Rewrite JSON with `New-Object Text.UTF8Encoding($false)`.

## Scheduled task result 267009

`267009` (`0x41301`) means the long-running task is currently running. Confirm the task state and loopback listener rather than treating this as failure.

## Tailscale needs login

Run `tailscale up --hostname=<unique-name>`, capture the official login URL, open it, and wait for the user. Never assume authentication completed.

## Funnel command appears to hang

Redirect stdout and stderr to files. If stdout says Funnel is not enabled, open the returned `https://login.tailscale.com/f/funnel?...` URL and wait for approval. Then rerun `tailscale funnel --bg --yes 10000`.

## Funnel status is empty

Require login state `Running`, online status, successful Funnel approval, and then rerun the background command. Do not deliver a VLESS link yet.

## Public DNS is missing

Poll Google DoH with bounded waits. Accept only externally returned public A/AAAA records. Do not substitute MagicDNS, the Tailscale `100.x` address, ULA IPv6, or localhost.

## Local test succeeds but external test fails

Inspect Funnel status, public DNS, TLS SNI, WebSocket Host/path, Xray error log, and the temporary client log. Force the test client to a Google DoH public edge while retaining the `.ts.net` hostname for TLS SNI and WebSocket Host.

## Exit IP differs

The request may have bypassed the proxy or used another exit route. Stop and diagnose routing; do not label the deployment successful.
