# Security advisory: active-check transport change bypasses host authentication

## Identification

| Field | Value |
| --- | --- |
| Project | Zabbix server |
| Tested version | `8.2.0alpha1` at `92bf0459aab62b51b964283f7e80a752a1c48398` |
| Severity | High, as assessed in the supplied finding; no official CVSS score asserted |
| Weakness | Improper authentication / conditional bypass of host transport and TLS identity checks |
| Candidate | `active-check-transport-rebinding` |
| Finding | `csf_8e0fc033b4174997045a5346` |
| Occurrence | `occ_5cf24b35a7a1c23a34ebfe25` |
| Original scan | `1f6ec3ae-0ba0-4248-b2ba-3298c279953b` |
| Validation date | 2026-12-29 UTC |
| CVE / vendor status | No assigned CVE or vendor response is recorded in this evidence |
| Fix status | No proposed patch or released fix was validated |

## Summary and impact

An unauthenticated client that knows a monitored host's name can submit an active-check request over plaintext. If auto-registration is enabled and the cached registration for that host records a different transport, the server skips the host's transport policy and TLS identity validation. The request can then receive active item configuration containing an expanded secret macro.

The completed lab run disclosed a synthetic `LIVE_ONLY_SECRET_…` value from a type-1 secret macro embedded in an active item key. It also changed the persisted auto-registration transport and metadata while the host remained configured for PSK-only communication. This demonstrates confidentiality loss and unauthorized registration-state modification under the prerequisites below. Disclosure of real downstream credentials depends on a deployment actually placing them in the returned active-check configuration.

This report does not establish exposure of every Zabbix secret, compromise of other accounts, execution of queued commands, RCE, or privilege escalation. It does not establish affected release ranges, proxy behavior, or certificate-mode exploitation. This is an application control-flow issue; the PoC does not defeat TLS or derive a PSK.

## Preconditions and attacker capabilities

1. The attacker can reach the server's active-check request entry point and knows an existing, monitored, server-managed host name.
2. At least one auto-registration action is enabled. In the fixture its condition deliberately does not match the victim host.
3. A cached auto-registration record exists with a different connection type. A genuine PSK agent establishes transport `2` before the attacker uses plaintext (`1`).
4. For the demonstrated secret disclosure, an enabled active item key includes a secret user macro that is expanded into the response.

The attacker supplies the host name and metadata. The attacker does not supply the legitimate agent PSK or a Zabbix UI/API credential. Administrator access is used only by the lab provisioner to create the synthetic fixture; it is not an attacker prerequisite on an already configured vulnerable deployment.

## Root cause and source references

All references below point to the exact tested upstream revision.

1. [`get_hostid_by_host_or_autoregister`, active.c lines 198–235](https://github.com/zabbix/zabbix/blob/92bf0459aab62b51b964283f7e80a752a1c48398/src/libs/zbxtrapper/active.c#L198-L235) enables auto-registration processing when the action count is nonzero and calculates change flags before checking the existing host's connection permissions. The separate auto-registration permission check is conditional on the host being unknown (`hostid == 0`).
2. [`zbx_dc_is_autoreg_host_changed`, dbconfig.c lines 9156–9209](https://github.com/zabbix/zabbix/blob/92bf0459aab62b51b964283f7e80a752a1c48398/src/libs/zbxcacheconfig/dbconfig.c#L9156-L9209) compares the incoming transport with the cached host registration. A difference sets `ZBX_AUTOREG_CHANGED_CONNECTION_TYPE`.
3. [`zbx_dc_check_host_conn_permissions`, dbconfig.c lines 9112–9136](https://github.com/zabbix/zabbix/blob/92bf0459aab62b51b964283f7e80a752a1c48398/src/libs/zbxcacheconfig/dbconfig.c#L9112-L9136) performs the configured transport check and TLS attribute validation only when that flag is absent. Thus a connection-type change derived from an unauthenticated request controls whether host authentication runs.
4. [`active.c` lines 488–522](https://github.com/zabbix/zabbix/blob/92bf0459aab62b51b964283f7e80a752a1c48398/src/libs/zbxtrapper/active.c#L488-L522) opens a secure macro context, expands active item key parameters and writes the resulting key into the response.

The trust-boundary error is using a registration change indicator as authorization to skip authentication. Changing only metadata is not the critical condition identified here; the transport-change flag is.

```mermaid
sequenceDiagram
    participant Agent as Legitimate PSK agent
    participant Server as Zabbix server
    participant Cache as Registration cache / database
    participant Client as Unauthenticated client
    Agent->>Server: Active checks using TLS-PSK
    Server->>Cache: Record host transport = 2
    Client->>Server: Plaintext active checks, same host name
    Server->>Cache: Compare incoming transport 1 with cached 2
    Cache-->>Server: Connection-type change flag
    Note over Server: Host transport / TLS identity checks skipped
    Server->>Cache: Persist transport 1 and supplied metadata
    Server-->>Client: Active item key with expanded secret
```

## Request and observed response

The wire format is the five-byte `ZBXD\x01` header, an eight-byte little-endian payload length and a JSON payload. The completed run's [redacted request](../evidence/live-20261229T084558Z-a5c105/02-disclosure-request.bin) contains:

```json
{"request":"active checks","host":"live-victim","version":"8.2.0","host_metadata":"unauthenticated-client","ip":"ATTACK_IP"}
```

The `version` field is supplied by the test client; the independently pinned server build determines the tested version. The JSON `ip` is also client supplied; `ATTACK_IP` is a privacy label in this sharing copy. The live client supplies its configured numeric address. The relay's actual socket peer is recorded separately in `02-disclosure-remote.json`.

The [actual response](../evidence/live-20261229T084558Z-a5c105/02-disclosure-response.bin), reformatted here for readability, was:

```json
{
  "response": "success",
  "config_revision": 2,
  "data": [{
    "key": "repro.metric[LIVE_ONLY_SECRET_897f888e2bf4]",
    "itemid": 72006,
    "delay": "1m",
    "lastlogsize": 0,
    "mtime": 0,
    "timeout": "3s"
  }]
}
```

## Controls and repeatability

The [completed run](../evidence/live-20261229T084558Z-a5c105/result.json) used real upstream server and agent binaries. All four plaintext requests originated from the Mac, through the fixed relay. Baseline plaintext was rejected, the PSK agent received its configuration, the transport-changing plaintext request disclosed the secret, subsequent same-transport plaintext was rejected, and plaintext was rejected after restoring the legitimate registration and disabling the action. Database queries confirmed both the registration change and the unchanged PSK-only host policy.

The same-transport control is significant: one arbitrary repeated request is not sufficient to reliably demonstrate this state-dependent issue. The harness stops the legitimate agent after registration so background refreshes cannot race the measurement.

## Remediation recommendations

Authenticate an existing host against its configured transport and TLS identity before using its configuration or permitting registration changes. A transport-change flag must not exempt a request from those checks. Keep registration state updates behind an appropriate authenticated decision, and separately validate any intended workflow for unknown hosts.

Regression coverage should verify that legitimate PSK clients continue to receive configuration; plaintext clients are rejected with no registration row, a PSK registration row and a plaintext row; metadata or transport changes cannot bypass checks; and enabling any auto-registration action does not weaken existing-host authentication. Rejected requests should not expose expanded secrets or mutate protected registration state.

Disabling the auto-registration action caused rejection in this fixture. That is a measured control, not a verified universal mitigation or a substitute for a vendor fix. Restricting access to the active-check listener can reduce who can reach the vulnerable entry point. Operational changes need deployment-specific review.

## Disclosure record

2026-12-29: local reproduction and real Mac-client evidence retained. A private research repository was prepared at the user's request. No vendor notification, public disclosure, CVE assignment, or fixed-version claim is implied. Add those events only when they actually occur.
