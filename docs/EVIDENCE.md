# Evidence inventory and provenance

## Completed real Mac run

Directory: [`live-20261229T084558Z-a5c105`](../evidence/live-20261229T084558Z-a5c105/)

- Mode: real Mac client through the fixed private relay.
- Nonce: `b727e4009034`.
- Test result: `confirmed`; exit code `0`.
- Test events: 2026-12-29 08:46:21–08:47:29 UTC.
- Synthetic value: `LIVE_ONLY_SECRET_897f888e2bf4`.
- Video: 77.134 seconds, H.264, 1920×1080 at 15 fps, no audio. Continuous server X11 capture, fully decoded successfully when retained.
- All four plaintext requests record the same actual Mac socket peer, represented here as `ATTACK_IP`, no supplied Zabbix credentials, and raw request/response bytes.

This directory is a redacted sharing copy of the completed run. Text, logs, script snapshots and protocol payloads use role labels. Encoded payloads and protocol lengths were updated consistently. `SHA256SUMS.json` verifies the redacted files; `original-full-run-manifest.json` retains original capture hashes as provenance only. Original byte-offset timing files are omitted because transcript lengths changed. The actual generated PSK file is excluded; setup secrets were omitted at collection time.

Useful files: [result](../evidence/live-20261229T084558Z-a5c105/result.json), [events](../evidence/live-20261229T084558Z-a5c105/events.jsonl), [disclosure socket evidence](../evidence/live-20261229T084558Z-a5c105/02-disclosure-remote.json), [recording metadata](../evidence/live-20261229T084558Z-a5c105/recording.json).

## User-supplied Mac desktop recording

[`media/mac-screen-recording.mov`](../media/mac-screen-recording.mov) is a privacy-redacted derivative of the supplied file. IP text is covered by opaque role labels; the recording has no cuts or speed changes. It was re-encoded at 15 fps. Original filename: `Screen Recording 2026-12-29 at 10.51.12.mov`. Duration: 79.132 seconds; 3440×1440; no audio track. It records both the real Mac terminal and the browser's live preview.

Visible nonce `1a4150717407` and synthetic value `LIVE_ONLY_SECRET_9c0db35a4551` match run `live-20261229T085122Z-bcb081`. The disclosure appears around 1:10. Server events establish the disclosure at 08:52:21.070 UTC, persisted state change at 08:52:33, and subsequent same-transport rejection at 08:52:44. The final disabled-action request never arrived; the run timed out at 08:54:48.230 UTC and retained `disposition: unresolved`, exit code `1`.

A [selected, redacted evidence subset](../evidence/live-20261229T085122Z-bcb081/) accompanies that clip. `original-full-run-manifest.json` is the original complete run's manifest retained as provenance; some files it lists are intentionally not included in this subset, including that run's long server video. The repository-level manifest and the subset’s own `SHA256SUMS.json` cover the redacted files actually included. This subset must not be presented as a completed passing run.

## Source provenance

- Source: official `zabbix/zabbix`, pinned commit `92bf0459aab62b51b964283f7e80a752a1c48398`.
- Declared version: `8.2.0alpha1`.
- Source archive: `https://codeload.github.com/zabbix/zabbix/tar.gz/92bf0459aab62b51b964283f7e80a752a1c48398`.
- Archive SHA-256: `3e0133acecc2c3777d06a3b1857f8a2c5f515f0f1a718b919decbe863ebf2e86`.
- Base image: `golang@sha256:6359592445455f2dbe2412bed411336035bc019a50017720d77454ffdd6d0f82`.
- Exact observed packages and binary hashes: [build evidence](../evidence/build/).

The original report referred to an unversioned source snapshot identified by `codex-security-snapshot/v1:sha256:06d33d80e30ae8c6e0ee3572ef91940b2f7a1e409316b5307870a1ac30975c26`. That complete snapshot was unavailable. The user authorized acquiring upstream's then-latest source. All 26 supplied excerpts matched the acquired source at their reported lines; full-tree equality with the original snapshot is **not established**. Do not describe this fixed pin as current latest indefinitely.

The earlier sealed five-finding validation archive remains local and unchanged; this repository focuses on the high-severity active-check finding. Its archive SHA-256 is `a9a847062bc44ce417bb5c6de12032b205b5b4b7fe6297ff092f4a7ed75fa52d`.

See [lab/provenance.json](../lab/provenance.json) for the original identifiers and original archive digest. The repository is a separate sharing package; it does not overwrite the original scan or evidence.

## Verification and interpretation

Run `python3 scripts/verify_evidence.py`. It checks every distributed file against the repository manifest, validates the completed run's redacted manifest, decodes all four protocol pairs, compares them with relay evidence, and checks the result assertions and persisted database rows. It also verifies the redacted clip's hash recorded in `media/provenance.json` and confirms that the associated partial run is labelled unresolved.

SHA-256 manifests detect changes relative to this package. They are not independent notarization. Request `.bin` files are application socket payloads, not packet captures. The original recorded Mac address comes from the fixed relay's socket peer; the Zabbix server itself sees the relay on loopback. The original observations, represented here by redacted videos and logs, support the narrowly stated lab outcome, not a claim about arbitrary deployments.

The runnable `lab/` controller includes the later clear-idle-screen and login-origin fixes and uses environment-based addresses. The historical script snapshots inside the completed run preserve the code structure used for the evidence, with IP literals redacted. They are not the configurable scripts to execute now. No new attack was launched merely to package this repository.

See [REDACTION.md](REDACTION.md) for the privacy transformation and integrity limitations.
