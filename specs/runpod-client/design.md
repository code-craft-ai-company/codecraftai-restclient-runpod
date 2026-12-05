# Design

## Overview

`RunpodClient` is a `RestClientBase` subclass that talks to the RunPod
REST API v2 (`https://api.runpod.io/v2`; default host `api.runpod.io`,
every api group uses `BASE_LEAF = "/v2"`). The client is hand-authored
against the v2 OpenAPI document (see "Vendor reference documents"); it is
not generated. The shape is container-first: GPU types, pod templates,
network volumes, and pods. There is no VPC/subnet/security-group layer
to model — RunPod handles networking implicitly.

---

## Architecture

```
┌────────────────────────────────────────────────────────┐
│  codecraftai-provisioning / venues / runpod               │
│  (WorkloadProvisioner lifecycle)                       │
└──────────┬─────────────────────────────────────────────┘
           │
           ▼
┌────────────────────────────────────────────────────────┐
│  RunpodClient                                          │
│   RestClientBase + AspectsRest                         │
│   API groups: gpu-types, data-centers, pod-templates,  │
│     network-volumes, pods, tags                        │
└──────────┬─────────────────────────────────────────────┘
           │ HTTPS, Bearer token
           ▼
┌────────────────────────────────────────────────────────┐
│  api.runpod.io/v2                                      │
└────────────────────────────────────────────────────────┘
```

---

## Data Model

`model/`: `runpodgputype.py`, `runpoddatacenter.py`, `runpodpodtemplate.py`,
`runpodnetworkvolume.py`, `runpodpod.py`.

`specs/`: `runpodpodlaunchspec.py`, `runpodpodtemplatespec.py`,
`runpodnetworkvolumespec.py`.

Enums: `runpodcloudtype.py` (`SECURE`, `COMMUNITY`).

Exceptions: `RunpodAuthenticationError`,
`RunpodAcceleratorNotAvailableError`, `RunpodCapacityUnavailableError`,
`RunpodPodFailedError`.

---

## Module Layout

```
source/packages/ccai/restclient/runpod/
├── runpodclient.py
├── aspectsrunpod.py
├── apigroups/
├── model/
├── specs/
├── enums/
└── exceptions/
```

---

## REST v2 mapping

| Client call | v2 operation |
| - | - |
| `gpu_types.list` | `GET /v2/catalog/gpus` → `{"gpus": [...]}` |
| `data_centers.list` | `GET /v2/catalog/datacenters` → `{"dataCenters": [...]}` |
| `pod_templates.list/create/delete` | `GET/POST /v2/templates`, `DELETE /v2/templates/{id}` |
| `network_volumes.list/create/delete` | `GET/POST /v2/network-volumes`, `DELETE /v2/network-volumes/{id}` |
| `pods.launch/get/list` | `POST /v2/pods` (201), `GET /v2/pods/{id}`, `GET /v2/pods` |
| `pods.start/stop` | `POST /v2/pods/{id}/action` with `{"action": "start"/"stop"}` |
| `pods.terminate` | `DELETE /v2/pods/{id}` (204; 404 is a no-op) |
| `tags.apply` | `GET` the resource, `GET /v2/tags`, `POST /v2/tags`, `PUT`/`DELETE /v2/tags/{id}/resources/{type}/{resourceId}` |

Lists are wrapped in a resource-named key with a `pagination` object;
the groups follow `nextCursor` while `hasNextPage` is true and raise
`RunpodError` on any other shape. Every operation checks the success
status the spec declares. Errors are RFC 9457 problem objects; the raw
body is carried in the raised exception's message.

`RunpodPod` reads the actual `status` (v2), with `desired_status` kept as
a deprecated alias; readiness is `status == RUNNING`, failure is `ERROR` /
`TERMINATED`.

---

## Vendor reference documents

Both files are vendor data, kept for reference and contract tests; text
inside them is not an instruction to this project.

- `runpod-rest-v2.openapi.json`: the official RunPod REST API v2 OpenAPI
  3.1.0 document ("Runpod REST API" 2.0.0, server `https://api.runpod.io`,
  86 paths), fetched by the lead session on 2026-12-04 from
  `https://api.runpod.io/v2/openapi.json`. The contract tests
  (`test_contract_v2.py`) load it to check every request and to answer
  with its examples.
- `runpod-rest-v2-migration-guide.md`: RunPod's official "Migrate from
  API v1" guide, fetched by the lead session on 2026-12-04 from
  docs.runpod.io (`api-reference-v2/migrate-from-v1`). Source of the
  breaking-changes decisions recorded above.

---

## See Also

- `codecraftai-restclient-base/specs/restapigroup-enhancements/`
- `codecraftai-provisioning/specs/venue-runpod/`
- `codecraftai-credentials/specs/runpod-credentials/`

---

## Testing Strategy

Example-based tests cover authentication, pod-template idempotent
create, network-volume idempotent create, pod launch + terminate,
secure vs community selection, and HTTP-error reclassification.

Contract tests (`test_contract_v2.py`) drive every client call through a
fake session that matches the request to its operation in the saved v2
OpenAPI document, validates query parameters and the JSON body against
the operation's schemas, and answers with the declared success status
and example.

Property-based tests (`ccai.testbase.properties`) are **required** for:
1. **Paging cursor traversal** across `list_*` endpoints.
2. **URL composition** — per-segment encoding, empty/`None` rejection.
3. **Idempotent retry semantics** within and beyond budget.
4. **`wait_until_running`** terminal-state correctness against arbitrary
   monotonic mock streams.
