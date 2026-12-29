# Reproduction, recording and reset

## Scope and requirements

The server scripts create a dedicated disposable Docker container, compile the pinned upstream server and genuine C agent, and use only synthetic data. `reset.sh` drops and recreates the **container's own** `zabbix` database. Run it through `lab.py`; it is not a maintenance script for an existing installation.

Server: Linux x86-64, Python 3.12+, Docker, internet access during the build, and capacity for a container limited to 4 GiB RAM and 4 CPUs plus source/build storage. The exact validated dependency versions are in [evidence/build/packages.tsv](../evidence/build/packages.tsv). Source and base image are pinned; Debian package repositories can change, so binary-identical rebuilds are not promised.

Mac: Python 3.9+ and Tailscale connectivity to the prepared server. No Docker, Zabbix credentials or PSK is required on the Mac. The controller access code authorizes provisioning and recording, not the Zabbix active-check request.

## Use the existing prepared server

`TARGET_IP` is the server and `ATTACK_IP` is the Mac. The controller uses port `18765`; the fixed relay uses `19051`. Supply the actual addresses as environment variables, never as committed configuration.

```bash
export ATTACK_IP="$(tailscale ip -4)"
read "TARGET_IP?Server Tailscale IP: "  # macOS zsh
export TARGET_IP
python3 lab/mac_client.py --output ~/Downloads/zabbix-poc
```

Enter the lab access code when prompted. Open `http://TARGET_IP:18765` to watch. The page remains blank with a waiting message until the Mac script starts. Previous recordings are collapsed and only play when selected.

Leave the client running until it prints **Verified recording** and **Verified evidence**. Seeing the secret confirms the disclosure step, but stopping there prevents the final controls and automatic downloads from completing. A disconnected client can leave the server waiting up to 120 seconds for the next request.

The resulting directory contains `live-poc.mp4`, `evidence.zip`, `mac-events.jsonl` and the Mac's exact request/response bytes. The client verifies the archive hashes, the video hash, and byte equality against server evidence.

## Build a new server lab

From the cloned repository root on Linux:

```bash
export TARGET_IP="$(tailscale ip -4)"
read -r -p "Mac Tailscale IP: " ATTACK_IP  # Linux bash
export ATTACK_IP
python3 lab/lab.py setup --work "$PWD/work/runtime"
python3 lab/lab.py serve --work "$PWD/work/runtime" --bind "$TARGET_IP" --port 18765
```

Keep `serve` running. In another terminal, from the same directory:

```bash
python3 lab/lab.py access --work "$PWD/work/runtime"
```

The access command prints a newly generated private code. Share it only with the intended lab operator. The code, cookie, PSK, database and build tree remain under `work/runtime`, which is ignored by Git.

Then run the Mac command above. Each run creates a fresh fixture and new synthetic secret. It does not reuse an old recording. Application ports are not published; after the build the container is disconnected from external Docker networks.

### Address configuration

`lab/mac_client.py` reads `TARGET_IP` and `ATTACK_IP`; `--server` and `--attack-ip` override them. `lab/mac_relay.py` requires `ATTACK_IP` and retains its exact source-IP allowlist. The controller passes both values into the isolated recording process. The host display uses role labels so newly recorded terminal screens do not print the deployment IPs.

Set the same pair on the server and Mac. The client verifies its actual source address against `ATTACK_IP`. Missing or invalid values fail before a PoC starts. The private controller and source-restricted relay remain in place. Your tailnet policy must allow the Mac to reach TCP `18765` and `19051`.

Future raw event logs contain the actual network evidence and remain ignored under `lab/runs/`; review/redact them before sharing. Historical snapshots in `evidence/…/scripts/` are redacted reference material; run the maintained `lab/` scripts.

### Server-local control

To run the same fixture with an unprivileged local client instead of a Mac:

```bash
python3 lab/lab.py record --work "$PWD/work/runtime" --mode local
```

This records a different actor mode, runs the plaintext client as `nobody`, and checks that it cannot read the agent's PSK. It is not evidence that a Mac sent the requests.

## What runs where

```text
Mac Python client (ATTACK_IP)
  ├─ HTTP :18765 -> private lab controller: start/status/download
  └─ TCP  :19051 -> allowlisted, phase-gated fixed relay
                       └─ docker exec -> container 127.0.0.1:10051
                                           Zabbix server + PostgreSQL
                                           genuine TLS-PSK agent
                                           Xvfb/xterm + FFmpeg
```

The relay accepts only the expected active-check request for `live-victim` while that phase is waiting. It forwards the actual bytes and returns the actual response. Zabbix sees a loopback peer; the relay records the real Mac socket peer separately. The transport is plaintext at the Zabbix application boundary, inside the private Tailscale path. This is not a direct public exposure of the native Zabbix listener.

The genuine agent uses the PSK to prime registration, receives configuration, and is stopped before the plaintext request. Its custom item only runs `echo 1`. Local database trust authentication and an administrator API login are fixture setup shortcuts.

## Reset and run again

Wait for the current run to finish, then run `mac_client.py` again. **Every new run automatically resets the disposable database.** No manual database commands are necessary. Check server status with:

```bash
python3 lab/lab.py status --work "$PWD/work/runtime"
```

Use the same original `--work` path throughout. For the pre-existing hosted lab, its controller already uses its original runtime path; do not create or reset a second lab just to repeat a Mac run.

To download the latest confirmed recording without starting a new run:

```bash
python3 lab/mac_client.py --server "$TARGET_IP" --download-last --output ~/Downloads/zabbix-poc
```

The script selects the latest **confirmed** run, not necessarily the most recent attempted run.

## Cleanup

After recording is complete, on a server you built with the commands above:

```bash
python3 lab/lab.py cleanup --work "$PWD/work/runtime"
```

This verifies retained run hashes, removes only the owned lab container, stops its viewer/relay, deletes the owned runtime directory, and preserves `lab/runs/`. It removes the acquired image reference only if it was absent from the initial inventory and is unused. It does not prune unrelated Docker resources. The previously hosted lab remains available at the user's request; creating this repository does not remove it.

## Troubleshooting

- **Unexpected source IP:** use the intended Mac's Tailscale route and the matching allowlist.
- **Origin not allowed:** open the exact `http://SERVER:18765/` address and log in there. The controller uses matching Host/Origin checks and `Referrer-Policy: same-origin`.
- **A run is already active:** wait for completion or the phase timeout before retrying.
- **Disclosure succeeded, final result unresolved:** inspect `result.json` and `events.jsonl`; retain the failure. Do not relabel an interrupted run as a fully passing test.
- **Build/source hash mismatch:** stop and investigate. Do not silently substitute another revision.
