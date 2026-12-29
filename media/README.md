# Live recordings

## Redacted Mac screen recording

[Open / download the redacted MOV](mac-screen-recording.mov).

This is a privacy-redacted copy of the user's 79-second desktop recording, not a replay generated from logs. It shows the actual Mac terminal beside the browser's live preview. If GitHub does not play MOV inline, download it and open it in QuickTime or another local player.

| Approximate time | Visible event |
| --- | --- |
| 0:00 | Clear waiting screen |
| 0:10 | Mac script starts and authenticates to the lab controller |
| 0:40 | Fresh fixture appears in the live terminal |
| 0:51 | Initial plaintext request rejected |
| 1:00 | Genuine PSK agent has obtained the secret-bearing configuration |
| 1:10 | Unauthenticated Mac receives the same synthetic secret |

This clip is from `live-20261229T085122Z-bcb081`. It ends before all controls complete. That run later timed out waiting for its final request and is preserved as an unresolved full-run attempt, with disclosure independently visible in its logs and video.

## Completed run with all controls

[Open / download the complete MP4](../evidence/live-20261229T084558Z-a5c105/live-poc.mp4).

This is a separate 77-second continuous server-side X11 capture of `live-20261229T084558Z-a5c105`. All four unauthenticated test requests were actually sent from the Mac. It contains the final passing result and supports the complete reproduction. It captures the server terminal, not the Mac desktop.

Both recordings have no audio. IP text is covered by opaque `ATTACK_IP` and `TARGET_IP` overlays, and the videos are re-encoded without cuts or speed changes. The proof image is extracted from the redacted completed-run video. Synthetic values and observed outcomes remain visible. Source hashes and derivative hashes are in [provenance.json](provenance.json) and the manifests. These are redacted derivatives, not byte-identical originals.
