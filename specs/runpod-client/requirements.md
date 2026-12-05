# Requirements

## Introduction

The `runpod-client` feature provides a REST client for RunPod, a
container-pod GPU cloud. The provisioning unit is the pod (container),
not a VM. This client exposes GPU type and pod template catalogs,
persistent (network) volumes, and the pod lifecycle (launch, inspect,
start, stop, terminate) needed by `venue-runpod` in
`codecraftai-provisioning`.

The client targets the RunPod REST API v2 (`https://api.runpod.io/v2`).
REST v1 (`rest.runpod.io/v1`) was retired by RunPod on 2026-11-15; the
authoritative v2 description is `runpod-rest-v2.openapi.json` in this
folder (see design.md, "Vendor reference documents").

Transport is REST on `RestClientBase`. Authentication uses
`RunpodApiKeyCredential`. Every behaviour-bearing method accepts
`aspects: Optional[AspectsRunpod] = None`, resolved to the client's
constructor aspects (default `DEFAULT_RUNPOD_ASPECTS`) when omitted.

---

## Requirements

### Requirement 1: Authenticate

#### Acceptance Criteria

1. WHEN the client is constructed with a `RunpodApiKeyCredential` THE
   SYSTEM SHALL configure `RestClientBase` with Bearer-token auth.
2. WHEN the credential is missing or empty THE SYSTEM SHALL raise
   `ConfigurationError`.
3. WHEN HTTP 401/403 is returned THE SYSTEM SHALL reclassify into
   `RunpodAuthenticationError`.

### Requirement 2: Enumerate GPU Types and Regions

#### Acceptance Criteria

1. WHEN the caller invokes `list_gpu_types(aspects)` THE SYSTEM SHALL
   call `GET /v2/catalog/gpus` and return `RunpodGpuType` records with
   model, memory and Secure / Community Cloud availability (`secure`,
   `community`).
2. WHEN the caller invokes `list_data_centers(aspects)` THE SYSTEM SHALL
   call `GET /v2/catalog/datacenters` and return `RunpodDataCenter`
   records (region, global networking, volume tiers, compliance).

### Requirement 3: Manage Pod Templates

#### Acceptance Criteria

1. WHEN the caller invokes `list_pod_templates(aspects)` THE SYSTEM SHALL
   return `RunpodPodTemplate` records.
2. WHEN the caller invokes `create_pod_template(spec, aspects)` THE
   SYSTEM SHALL POST a v2 `CreateTemplateRequest` (`image`, `disk`,
   `args`) to `/v2/templates` and return a `RunpodPodTemplate`. An existing
   template with the same name SHALL be returned (idempotent create).
3. WHEN `delete_pod_template(template_id, aspects)` is called against an
   unknown id THE SYSTEM SHALL succeed as a no-op.

### Requirement 4: Manage Network Volumes (Persistent Storage)

#### Acceptance Criteria

1. WHEN the caller invokes `create_network_volume(spec, aspects)` THE
   SYSTEM SHALL POST a v2 `CreateNetworkVolumeRequest` (`dataCenter`,
   optional `type`) to `/v2/network-volumes` and return a
   `RunpodNetworkVolume`. An existing
   volume with the same name in the same data center SHALL be returned
   (idempotent create).
2. WHEN the caller invokes `list_network_volumes(aspects)` THE SYSTEM
   SHALL follow paging cursors.
3. WHEN `delete_network_volume(volume_id, aspects)` is called against
   an unknown id THE SYSTEM SHALL succeed as a no-op.

### Requirement 5: Launch and Manage Pods

#### Acceptance Criteria

1. WHEN the caller invokes `launch_pod(spec, aspects)` where `spec` is a
   `RunpodPodLaunchSpec` (gpu_type, gpu_count, template_id, image_name,
   name, container_disk_gb, volume_mounts, volume_mount_paths, ports, env,
   cloud_type, data_center_ids, start_ssh) THE SYSTEM SHALL POST a nested
   v2 `CreatePodRequest` (`gpu: {id, count}`, `image` or `templateId`,
   `disk`, `cloud`, `mounts.network`, `args`) to `/v2/pods` and return the
   `201` `RunpodPod` record. Any other status (including a `202` queued
   pod) SHALL raise `RunpodError`.
1a. WHEN `ports` is omitted THE SYSTEM SHALL send the former v1 default
   ports (`8888/http`, `22/tcp`), because v2 has no default; WHEN neither
   `image_name` nor `template_id` is given, or several network volumes
   lack mount paths, THE SYSTEM SHALL raise `SemanticError`.
2. WHEN the spec requests a GPU type that is not available in any
   data center THE SYSTEM SHALL raise `RunpodAcceleratorNotAvailableError`.
3. WHEN the caller invokes `get_pod(pod_id, aspects)` THE SYSTEM SHALL
   return the current pod state including public ports and runtime ssh
   endpoint.
4. WHEN the caller invokes `start_pod(pod_id, aspects)` or
   `stop_pod(pod_id, aspects)` THE SYSTEM SHALL POST `{"action": "start"}`
   / `{"action": "stop"}` to `/v2/pods/{id}/action` and return the
   updated `RunpodPod` record.
5. WHEN the caller invokes `terminate_pod(pod_id, aspects)` THE SYSTEM
   SHALL DELETE the pod. Terminating an already-terminated pod SHALL
   succeed as a no-op.
6. WHEN the caller invokes `list_pods(aspects)` (or any other v2 list)
   THE SYSTEM SHALL read the resource-named array (`pods`, `templates`,
   `networkVolumes`, `tags`) and follow `pagination.nextCursor` until
   `pagination.hasNextPage` is `false`. A body without the array or the
   `pagination` object SHALL raise `RunpodError` (never an empty list).

### Requirement 6: Cloud-Type Selection (Secure vs Community)

#### Acceptance Criteria

1. WHEN `RunpodPodLaunchSpec.cloud_type` is not one of `SECURE` or
   `COMMUNITY` THE SYSTEM SHALL raise `SemanticError`.
2. WHEN the spec asks for `SECURE` capacity that is unavailable in any
   data center THE SYSTEM SHALL raise `RunpodCapacityUnavailableError`.

### Requirement 7: Wait Until a Pod Is Running

#### Acceptance Criteria

1. WHEN the caller invokes `wait_until_running(pod_id, aspects)` THE
   SYSTEM SHALL poll `get_pod` at the interval dictated by aspects until
   the actual v2 `status` is `RUNNING` (`PROVISIONING`, `STARTING` and
   `EXITED` keep polling).
2. WHEN the timeout elapses THE SYSTEM SHALL raise `TimeoutError`.
3. WHEN the pod's status is `ERROR` or `TERMINATED` THE SYSTEM SHALL raise
   `RunpodPodFailedError`.
4. WHEN a poll fails with a connection failure the caller's aspects allow
   (`aspects.allows_connection_exception`) THE SYSTEM SHALL treat it as a
   missed poll; every other exception SHALL propagate (D31).

### Requirement 8: Tagging

#### Acceptance Criteria

1. WHEN the caller invokes `apply_tags(resource_type, resource_id, tags, aspects)`
   for `pods` or `networkvolumes` THE SYSTEM SHALL leave every key of
   `tags` attached with exactly the given value: detach a tag with the
   same key and another value, attach an existing `{key, value}` tag
   (`PUT /v2/tags/{id}/resources/{type}/{resourceId}`), or create it
   already attached (`POST /v2/tags` with `resources`). Other keys are
   left alone.
2. WHEN `resource_type` is `templates` THE SYSTEM SHALL raise
   `NotImplementedError` (v2 tags attach only to POD, CLUSTER,
   SERVERLESS_ENDPOINT and NETWORK_VOLUME).

### Requirement 9: URL Composition

#### Acceptance Criteria

1. Per-segment percent-encoding; empty/`None`/`.`/`..` identifiers
   raise `SemanticError`.

### Requirement 10: Aspects on Every Behaviour-Bearing Call

#### Acceptance Criteria

1. THE SYSTEM SHALL accept `aspects: Optional[AspectsRunpod] = None`
   as a named-only parameter on every I/O method; no behaviour-modifying
   decorators.
2. WHEN a call omits `aspects`, THE SYSTEM SHALL use the aspects the
   client was constructed with (default `DEFAULT_RUNPOD_ASPECTS`).
