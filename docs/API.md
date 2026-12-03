# Dashboard HTTP API

The dashboard is a loopback-only web server. There is no authentication
because there is no remote access: it binds `127.0.0.1`, rejects any request
whose `Host` header is not a loopback name, and rejects cross-origin
mutations. Automation on the same machine can call it directly.

```
python -m lanbridge dashboard --port 8770
curl -s http://127.0.0.1:8770/api/health
```

## Routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | the UI shell (`index.html`) |
| GET | `/static/*` | CSS and JavaScript, `no-cache` + `Last-Modified` |
| GET | `/api/state` | everything the UI renders, in one call |
| GET | `/api/probe` | ICMP reachability to gateway and bridge node |
| GET | `/api/file?path=...` | read-only preview of a generated file |
| GET | `/api/health` | liveness and build details |
| POST | `/api/preflight` | what blocks a transport, plus the command |
| POST | `/api/generate` | write transport files under `out/` |
| PUT | `/api/settings` | validate and save `lanbridge.toml` |

`HEAD` is answered on `/`, `/static/*` and `/api/health`.

## `/api/health`

```json
{
  "ok": true,
  "version": "0.1.0",
  "python": "3.12.4",
  "platform": "Windows 11 (AMD64)",
  "pid": 4412,
  "uptime_s": 128.4
}
```

Suitable for a supervisor or a `curl` check. Always `200` while the process is
alive.

## `/api/state`

The largest response: machine snapshot, link derivation, traffic history,
session timers, saved settings, derived network values, doctor results,
transport catalogue, guide content and generated files.

The `link.state` field is the honesty rule:

| Value | Meaning |
|---|---|
| `linked` | a **virtual** device holds an address inside `site.subnet` |
| `adapter` | a virtual device exists but has no address in the subnet |
| `offline` | no virtual device is present |

A physical NIC on the AP LAN never produces `linked`; the state claims a
bridge only when the bridge endpoint itself is on the segment.

## `/api/probe`

```json
{
  "gateway": {"host": "192.168.50.1", "ok": true, "rtt_ms": 2.1},
  "bridge": {"host": "192.168.50.240", "ok": false, "rtt_ms": null},
  "at": 1763000000.12
}
```

Runs the platform ping with a short timeout. Never raises: a failed probe is
`"ok": false`.

## `/api/preflight` and `/api/generate`

Both take a JSON body:

```json
{"transport": "softether", "role": "client"}
```

`role` is only used by generate (`host`, `client`, `both`). Preflight returns
`ready`, a list of `steps` (`{ok, text, fix}`), the exact `command` to run and
`notes`. **The server never executes that command** - the UI shows it so you
can read it first. Generate writes text files under `--out` (`out/` by
default) and returns `{"written": [{"path", "size"}], "state": {...}}`.

## `/api/settings`

`PUT` with a partial settings document; missing sections are merged from the
current config:

```json
{"site": {"subnet": "192.168.50.0/24"}, "client": {"static_ip": "192.168.50.77"}}
```

- `200` - saved; body is a fresh `/api/state`.
- `422` - a value is unusable (bad CIDR, non-IPv4 address, port out of range).
  The saved file is left untouched. The `error` string names the field.
- `403` - `Host` or `Origin` is not loopback.

## `/api/file`

Reads a file **inside** the output directory only; anything that resolves
outside it is `403`. Files above 128 KB are `413` rather than previewed.
Response: `{"path": "softether-client/client.ps1", "content": "..."}`.

## Errors and limits

| Status | When |
|---|---|
| `400` | invalid JSON body, or a foreign `Host` header |
| `403` | path traversal, or a cross-origin mutation |
| `404` | unknown route or file |
| `413` | preview file too large |
| `422` | settings failed validation |

Request bodies are capped at 256 KB. API responses are `Cache-Control:
no-store`; static files are revalidated with `Last-Modified`. Every response
carries a strict CSP, `X-Frame-Options: DENY` and
`Cross-Origin-Opener-Policy: same-origin`.
