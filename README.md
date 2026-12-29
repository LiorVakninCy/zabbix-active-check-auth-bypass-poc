# Zabbix active-check authentication bypass

**High severity — reproduced in an isolated lab.** An unauthenticated active-check request naming an existing PSK-only host can receive a secret-bearing item key when its transport differs from the cached auto-registration transport.

This is a private, CVE-style research report. **No CVE identifier, vendor acknowledgement, or released fix is documented in this evidence.** The affected revision demonstrated here is Zabbix `8.2.0alpha1`, commit [`92bf0459aab62b51b964283f7e80a752a1c48398`](https://github.com/zabbix/zabbix/commit/92bf0459aab62b51b964283f7e80a752a1c48398). Other versions have not been established as affected.

## Start here

- [Security advisory](docs/ADVISORY.md): prerequisites, root cause, impact, controls and remediation recommendations.
- [Reproduce the PoC](docs/REPRODUCE.md): Linux server setup, actual Mac client, recording, reset and cleanup.
- [Evidence and limitations](docs/EVIDENCE.md): completed run, supplied clip, hashes and source provenance.
- [Video guide](media/README.md): redacted copies of the Mac recording and complete server capture.

[![Successful disclosure in the completed run](evidence/live-20261229T084558Z-a5c105/proof-frame.png)](evidence/live-20261229T084558Z-a5c105/live-poc.mp4)

**Videos:** [Redacted Mac screen recording](media/mac-screen-recording.mov) · [Complete live server capture, all controls passing](evidence/live-20261229T084558Z-a5c105/live-poc.mp4).

The Mac clip shows disclosure at approximately **1:10**. Its associated run later timed out waiting for the final control request. The separate completed run contains all four real Mac requests and a successful final result. Both are retained and clearly distinguished.

## What was observed

| Step | Result |
| --- | --- |
| Plaintext request before legitimate registration | Rejected |
| Genuine Zabbix agent using the host PSK | Receives configuration; cached registration transport becomes `2` |
| Unauthenticated plaintext request for the same host | Receives `repro.metric[LIVE_ONLY_SECRET_…]` |
| Database state after disclosure | Registration changes to plaintext (`1`); host policy remains PSK-only (`2/2`) |
| Repeat plaintext with the same cached transport | Rejected |
| Restore legitimate registration, disable the auto-registration action, retry plaintext | Rejected |

The action was enabled but deliberately **did not match** the host. A matching host-add action was not required in the demonstrated case. All data and secrets were synthetic. No downstream account use, remote code execution, or privilege escalation was tested.

## Configure the addresses

`ATTACK_IP` identifies your Mac; `TARGET_IP` identifies the server. Set them in your terminal; the repository contains no fixed deployment addresses.

```bash
export ATTACK_IP="$(tailscale ip -4)"
read "TARGET_IP?Server Tailscale IP: "  # macOS zsh
export TARGET_IP
python3 lab/mac_client.py --output ~/Downloads/zabbix-poc
```

For Bash, use `read -r -p "Server Tailscale IP: " TARGET_IP` instead. If the Tailscale CLI is unavailable, copy your Mac's IPv4 from the Tailscale app and set `ATTACK_IP` manually. Enter the separately supplied lab access code. Watch `http://TARGET_IP:18765`, substituting your server address. The viewer stays clear until the script starts. See [the full guide](docs/REPRODUCE.md) for server configuration.

## Verify the retained evidence

```bash
python3 scripts/verify_evidence.py
```

This checks the repository SHA-256 manifest and the completed run's protocol bytes and assertions. It does not start the lab or send network requests.

The shared evidence uses `ATTACK_IP` and `TARGET_IP` throughout text, encoded payloads, and video overlays. It is an explicitly redacted derivative; original evidence remains local. See [redaction details](docs/REDACTION.md). Live controller credentials, generated PSKs, databases and source/build trees are excluded.
