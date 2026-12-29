# IP redaction

`ATTACK_IP` means the Mac client. `TARGET_IP` means the server. The original numeric addresses are not included in the replacement mapping.

## Shared evidence

All address literals in documents, source snapshots, event logs and terminal transcripts were replaced. Base64-encoded relay payloads were decoded, redacted and re-encoded. The same change was made to binary protocol payloads and their length headers. These files are **redacted derivatives** and must not be described as the exact original bytes sent on the network. The original data remains retained locally outside this repository.

Both videos have opaque role-label overlays covering IP text, with original timing and actions retained. They have been re-encoded; the proof image is a frame extracted from the redacted video. The original footage and original screenshot are not shipped. The synthetic secret, success response, database-state observations and controls remain visible.

`SHA256SUMS.json` files verify the redacted sharing copy. `original-full-run-manifest.json` files are original capture manifests retained for provenance; their hashes intentionally do not describe the modified files. Byte-offset terminal timing files were omitted. Historical script snapshots contain labels and are reference material; `lab/` contains the configurable executable scripts.

## Runnable configuration

The Mac client reads `ATTACK_IP` and `TARGET_IP` from environment variables, with `--attack-ip` and `--server` overrides. The server requires the intended client address for its relay allowlist and passes endpoint configuration into the isolated recorder. There are no usable deployment addresses hard-coded into these scripts. New raw evidence stays under the ignored `lab/runs/` directory and needs review before sharing.

## Repository history

The published branch history is replaced by a redacted snapshot so a normal fresh clone does not include the earlier IP-bearing commit. Existing clones, downloads and GitHub cached views are not erased by a history rewrite. Re-clone instead of merging an old local branch back into this repository. [GitHub's removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) describes these limitations.
