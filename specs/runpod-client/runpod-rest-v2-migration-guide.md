# Migrate from API v1

> Move your integrations from the Runpod REST API v1 to the v2 base URL, endpoints, and request and response shapes.

The Runpod REST API v2 reorganizes resource paths, consolidates Pod lifecycle actions, and standardizes request and response shapes. This guide maps the v1 surface you know to its v2 equivalent so you can update your integrations with confidence.

Read this guide if you have an existing integration built against REST API v1 or the GraphQL API. REST API v1 is deprecated and will be retired on November 15, 2026. Migrate your integrations to v2 before that date. For a complete list of changes that can break a migrated integration, see [Breaking changes](#breaking-changes).

## What changed at a glance

* The base URL moves from `https://rest.runpod.io/v1` to `https://api.runpod.io/v2`. Update every request to the new host and version prefix.

* The OpenAPI schema also moves accordingly, from `https://rest.runpod.io/v1/openapi.json` to `https://api.runpod.io/v2/openapi.json`. Regenerate any client or tooling against the v2 schema.

* Authentication is unchanged. Continue to pass your [Runpod API key](https://docs.runpod.io/get-started/credentials.md) as an HTTP Bearer token in the `Authorization: Bearer RUNPOD_API_KEY` header. You don't need to change key management or scopes to call v2.

## Breaking changes

Breaking changes between v1 or GraphQL and v2 fall into three classes:

* **Renamed or moved:** the request fails with an error, so you find these right away.
* **Same name, different behavior:** the request succeeds, but the result is different. These can pass your tests, so check each one.
* **Removed:** the capability has no v2 equivalent.

Changes marked **(GraphQL only)** apply only if you're migrating from the GraphQL API.

### Renamed or moved

v2 rejects unknown fields in request bodies. A field that was renamed or moved returns a `422` error that names it, for example `additional properties 'dataCenterId' not allowed`. A renamed path returns a `404`. The [endpoint mapping](#endpoint-mapping) and [request and response shape changes](#request-and-response-shape-changes) sections cover most of these. The following changes aren't covered there:

| Change | v1 or GraphQL | v2 |
| - | - | - |
| CUDA constraints | Top-level `allowedCudaVersions` and `minCudaVersion` | `gpu.allowedCudaVersions` and `gpu.minCudaVersion`. Sending both returns a `400`. |
| GPU host filters | `minRAMPerGPU` and `minVCPUPerGPU` | `gpu.minRamPerGpu` and `gpu.minVcpuCountPerGpu` |

> [!WARNING]
>
> Unknown query parameters don't return an error. For example, `GET /v2/pods?desiredStatus=RUNNING` ignores the filter and returns every Pod. Filter list results in your own code instead.

### Same name, different behavior

These changes pass validation, so they don't return an error:

| Field or path | v1 or GraphQL | v2 | What to do |
| - | - | - | - |
| `/billing/endpoints` | Serverless billing | Public Endpoint billing | Use `/v2/billing/serverless` for Serverless billing. |
| `flashboot` | Boolean | `OFF`, `FLASHBOOT`, or `PRIORITY_FLASHBOOT`. Defaults to `OFF`. | Set it explicitly to keep FlashBoot on. |
| `ports` | Defaults to `8888/http,22/tcp` | No default | List every port you need, including `22/tcp` for SSH. |
| Pod storage | Every Pod gets a 20 GB volume at `/workspace` | Without `mounts`, the Pod has no persistent storage | Add `mounts` to keep data across restarts. |
| `idleTimeout` | Accepted with any scaler | Rejected on queue-based endpoints that scale by request count | Remove it from those endpoints. |
| `executionTimeoutMs` → `timeout` | Set on the endpoint | Don't rely on the default value | Set `timeout` explicitly. |
| `desiredStatus` → `status` | The requested state | The actual state, including `PROVISIONING`, `STARTING`, and `ERROR` | Handle `ERROR` in polling loops. |
| `dockerStartCmd` → `args` | An array of arguments | A single string | Quote arguments that contain spaces, or send the array as `cmd`. |
| `dockerEntrypoint` → `entrypoint` | Separate override | Array, stored with `cmd` in `args` | Don't send `args` together with `entrypoint` or `cmd` unless they describe the same command. |
| `templateId` | The resource stays linked to the template | The template is copied when you create the resource | Update each Pod or endpoint directly. Template edits don't reach existing resources. |
| Pod storage updates | `PATCH` with `volumeInGb` or `volumeMountPath` | The mount type is fixed at creation. You can't change or clear mounts. | Create a new Pod to change its storage. |
| List responses | One response with every item | Paginated, up to 1,000 items per page | Follow `pagination.nextCursor` until `pagination.hasNextPage` is `false`. |
| `env` (GraphQL only) | `[{key, value}]` | `{"KEY": "value"}` | Update code that reads environment variables back. |
| `stockStatus` → `availability` (GraphQL only) | `High`, `Medium`, `Low`, `None` | `HIGH`, `MEDIUM`, `LOW`, `NONE` | Update comparisons to uppercase values. |
| `cloudType` → `cloud` (GraphQL only) | Accepts `ALL` | `SECURE` or `COMMUNITY` | Choose one, or try one and fall back to the other. |

### Removed

These capabilities have no v2 equivalent:

| Capability | v1 or GraphQL | v2 alternative |
| - | - | - |
| Pod GPU fallback list | `gpuTypeIds` with several GPU types | A Pod takes one GPU type. Check availability with [List GPU types](https://docs.runpod.io/api-reference-v2/catalog/list-gpu-types.md), then retry with the next type in your own code. Serverless endpoints still accept several GPU pools. |
| Pod `reset` action | `POST /pods/{podId}/reset` | None. The `action` field accepts `start`, `stop`, `restart`, and `terminate`. |
| Spot Pods | `interruptible`, `podRentInterruptable`, `podBidResume` | None. |
| Savings plans | `savingsPlans`, `adjustedCostPerHr` | None. |
| Country placement | `countryCodes` | Find data centers in those countries with [List GPU types](https://docs.runpod.io/api-reference-v2/catalog/list-gpu-types.md), then pass them in `dataCenterIds`. |
| Bandwidth and public IP placement | `minDownloadMbps`, `minUploadMbps`, `minDiskBandwidthMBps`, `supportPublicIp` | None. |
| Server-side list filters | `desiredStatus`, `includeMachine`, and other query parameters | Filter in your own code after reading every page. |
| Host machine details | `machineId`, `podHostId` | `dataCenterId` only. |
| Account balance (GraphQL only) | `myself { clientBalance }` | None. Keep using the GraphQL API for this. |
| Volume encryption flag | `volumeEncrypted` | None. |

## Endpoint mapping

Most resources keep the same concept but move to a new path. The following table maps each v1 resource to its v2 path.

| Resource | v1 path | v2 path |
| - | - | - |
| Pods | `/pods` | `/v2/pods` |
| Serverless | `/endpoints` | `/v2/serverless` |
| Templates | `/templates` | `/v2/templates` |
| Network volumes | `/networkvolumes` | `/v2/network-volumes` |
| Registries | `/containerregistryauth` | `/v2/registries` |
| Instant Clusters | No equivalent | `/v2/clusters` |
| Pod billing | `/billing/pods` | `/v2/billing/pods` |
| Serverless billing | `/billing/endpoints` | `/v2/billing/serverless` |
| Network volume billing | `/billing/networkvolumes` | `/v2/billing/network-volumes` |

v2 generalizes path parameters: where v1 used resource-specific names such as `{podId}`, `{endpointId}`, `{networkVolumeId}`, `{templateId}`, and `{containerRegistryAuthId}`, v2 uses a single generic `{id}` parameter across resources.

## Consolidated Pod lifecycle

In v1, each Pod state change had its own endpoint: `POST /pods/{podId}/start`, `/stop`, `/reset`, and `/restart`. In v2, these collapse into a single [Pod state transition endpoint](https://docs.runpod.io/api-reference-v2/pods/trigger-a-pod-state-transition.md), `POST /v2/pods/{id}/action`, whose request body carries the desired action as `{"action":"start|stop|restart|terminate"}`. Deletion still uses [`DELETE /v2/pods/{id}`](https://docs.runpod.io/api-reference-v2/pods/terminate-a-pod).

For in-place changes to a Pod, v2 replaces v1's `POST /pods/{podId}/update` with a standard [PATCH request](https://docs.runpod.io/api-reference-v2/pods/update-a-pod.md) to `PATCH /v2/pods/{id}`. Serverless follows the same pattern: v2 drops v1's `POST /endpoints/{id}/update` in-place variant in favor of `PATCH /v2/serverless/{id}`.

The following example shows how stopping a Pod changes between versions.

```bash v1 theme={"theme":{"light":"github-light","dark":"github-dark"}}
curl --request POST \
  --url https://rest.runpod.io/v1/pods/{podId}/stop \
  --header 'Authorization: Bearer RUNPOD_API_KEY'
```

```bash v2 theme={"theme":{"light":"github-light","dark":"github-dark"}}
curl --request POST \
  --url https://api.runpod.io/v2/pods/{id}/action \
  --header 'Authorization: Bearer RUNPOD_API_KEY' \
  --header 'Content-Type: application/json' \
  --data '{"action":"stop"}'
```

Instead of targeting a dedicated `/stop` path, v2 sends the same `POST .../action` request for every lifecycle transition and selects the operation with the `action` field in the request body.

## Request and response shape changes

The v2 request and response formats differ from v1. The most impactful changes are nested create bodies, wrapped list responses, and standardized error objects. Full field-by-field mapping is out of scope for this guide; see the linked reference pages for complete schemas.

### Nested create bodies

* In v1, create bodies are flat, with top-level fields such as `gpuCount`, `gpuTypeIds`, `imageName`, `containerDiskInGb`, `volumeInGb`, `env`, and `ports`. The v2 `CreatePodRequest` is nested: `name` and `image` are required, GPU settings live under `gpu: {id, count}`, CPU settings under `cpu`, and storage under `mounts`. The `cloud` field defaults to `SECURE`, and you must set exactly one of `gpu` or `cpu`. See [Create a Pod](https://docs.runpod.io/api-reference-v2/pods/create-a-pod.md) for the full request schema.

* Serverless endpoint creation changes more than its path. In v1, `EndpointCreateInput` requires a `templateId`. v2's `CreateEndpointRequest` still supports `templateId`: you can create an endpoint from a template ID, or provide the container details directly with `name`, `image`, and `gpu`. When you create from a template, `image` is optional because the template supplies it. Worker and scaling settings nest under `workers` and `scaling`, replacing v1's flat `workersMin`, `workersMax`, `scalerType`, and `idleTimeout`. See [Create a Serverless endpoint](https://docs.runpod.io/api-reference-v2/serverless/create-a-serverless-endpoint.md) for the full schema.

* Templates share the same container-field renames as Pods: v1's `imageName`, `containerDiskInGb`, `isPublic`, and `containerRegistryAuthId` become `image`, `disk`, `public`, and a nested `registry` in v2. See [Create a template](https://docs.runpod.io/api-reference-v2/templates/create-a-template.md).

* Network volume creation renames `dataCenterId` to `dataCenter` and adds an optional `type` field for selecting the storage tier (`STANDARD` or `HIGH_PERFORMANCE`). See [Create a network volume](https://docs.runpod.io/api-reference-v2/network-volumes/create-a-network-volume.md).

### Wrapped list responses

In v1, list endpoints return a bare JSON array. In v2, list responses wrap the array in an object keyed by the resource name.

```json v1 theme={"theme":{"light":"github-light","dark":"github-dark"}}
[
  { "id": "pod-1" },
  { "id": "pod-2" }
]
```

```json v2 theme={"theme":{"light":"github-light","dark":"github-dark"}}
{
  "pods": [
    { "id": "pod-1" },
    { "id": "pod-2" }
  ]
}
```

The v2 wrapper key matches the resource: `GET /v2/pods` returns `{"pods":[...]}`, Serverless returns `{"endpoints":[...]}`, templates return `{"templates":[...]}`, network volumes return `{"networkVolumes":[...]}`, and registries return `{"registries":[...]}`. See [List Pods](https://docs.runpod.io/api-reference-v2/pods/list-pods.md) for a complete example.

### RFC 9457 error objects

In v1, errors return a simple `{"message":"..."}` object. In v2, errors follow the RFC 9457 problem format with required `title`, `status`, and `detail` fields, plus an optional `errors` array of validation strings.

As in v1, Runpod returns a `403` when a valid API key lacks access to the requested resource—but in v2 that response now uses the problem format shown here.

```json v1 theme={"theme":{"light":"github-light","dark":"github-dark"}}
{
  "message": "Pod not found"
}
```

```json v2 theme={"theme":{"light":"github-light","dark":"github-dark"}}
{
  "title": "Not Found",
  "status": 404,
  "detail": "The requested Pod does not exist."
}
```

## New in v2

* The v2 API adds capabilities that have no v1 equivalent.

* Catalog endpoints let you browse available compute without provisioning it: `GET /v2/catalog/gpus` and `/gpus/{id}`, `/cpus` and `/cpus/{id}`, and `/datacenters` and `/datacenters/{id}`. See [List GPU types](https://docs.runpod.io/api-reference-v2/catalog/list-gpu-types.md).

* Pod log streaming exposes `GET /v2/pods/{id}/logs` so you can follow a Pod's output over the API. See [Stream Pod logs](https://docs.runpod.io/api-reference-v2/pods/stream-pod-logs.md).

* Serverless observability adds worker and release visibility through `GET /v2/serverless/{id}/workers`, `/workers/{workerId}/logs`, and `/releases`. See [List Serverless endpoint workers](https://docs.runpod.io/api-reference-v2/serverless/list-serverless-endpoint-workers.md), [Stream Serverless worker logs](https://docs.runpod.io/api-reference-v2/serverless/stream-serverless-worker-logs.md), and [List Serverless endpoint releases](https://docs.runpod.io/api-reference-v2/serverless/list-serverless-endpoint-releases.md).

* Registry ECR delegations manage delegated registry access with `GET` and `POST /v2/registries/delegations` and `DELETE /v2/registries/delegations/{id}`. These endpoints aren't yet covered by a dedicated reference page during beta; consult the [v2 OpenAPI schema](https://docs.runpod.io/api-reference-v2/overview.md) for their request and response formats.

* Expanded billing adds an aggregated history at `GET /v2/billing` alongside Serverless, Public Endpoint, and Instant Clusters histories, going beyond v1's Pods, endpoints, and network volume breakdowns. See [Get aggregated billing history](https://docs.runpod.io/api-reference-v2/billing/get-aggregated-billing-history.md).

## Next steps

> [card] [API v2 overview](https://docs.runpod.io/api-reference-v2/overview.md)
>
> Review the v2 base URL, authentication, and available resources.

> [card] [Create a Pod](https://docs.runpod.io/api-reference-v2/pods/create-a-pod.md)
>
> See the nested v2 request schema for provisioning a Pod.

> [card] [List Serverless endpoints](https://docs.runpod.io/api-reference-v2/serverless/list-serverless-endpoints.md)
>
> Query your Serverless endpoints with the wrapped v2 response.

> [card] [List GPU types](https://docs.runpod.io/api-reference-v2/catalog/list-gpu-types.md)
>
> Browse available GPU types with the new catalog endpoints.

> [card] [Migrate with your coding agent](https://docs.runpod.io/get-started/agent-skills.md#migrate-an-existing-integration)
>
> Use the `/runpod:migrate` command to inventory and rewrite your integration automatically.
