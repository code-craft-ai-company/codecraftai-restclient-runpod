"""
    .. module:: test_contract_v2
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Contract tests for the RunPod REST v2 client.  Every call
                   goes through :class:`SpecDrivenSession`, which matches the
                   request to an operation of the saved v2 OpenAPI document
                   (``specs/runpod-client/runpod-rest-v2.openapi.json``),
                   checks the query parameters and JSON body against the
                   operation's schemas, and answers with the operation's
                   declared success status and example.  No network is used.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from ccai import testbase


from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.enums.runpodcloudtype import RunpodCloudType
from ccai.restclient.runpod.exceptions.runpoderrors import (
    RunpodAuthenticationError, RunpodError, RunpodPodFailedError
)
from ccai.restclient.runpod.runpodclient import RunpodClient
from ccai.restclient.runpod.specs.runpodnetworkvolumespec import (
    RunpodNetworkVolumeSpec
)
from ccai.restclient.runpod.specs.runpodpodlaunchspec import (
    RunpodPodLaunchSpec
)
from ccai.restclient.runpod.specs.runpodpodtemplatespec import (
    RunpodPodTemplateSpec
)

from .contractsupport import (
    SpecDrivenSession, load_spec, response_example
)
from .testsupport import TEST_HOST, make_credential


# GPU type, data center and pod ids used by the spec's own examples.
_SPEC_GPU = "NVIDIA GeForce RTX 4090"
_SPEC_POD_ID = "7h9k2m4n6p"


def _contract_client(**aspect_options) -> tuple:
    """
        Build a client whose constructor aspects carry a spec-driven session.

        :param aspect_options: Extra :class:`AspectsRunpod` options.

        :returns: ``(client, session)``.
    """
    session = SpecDrivenSession()
    aspects = AspectsRunpod(session=session, **aspect_options)
    client = RunpodClient(credential=make_credential(), host=TEST_HOST,
                          aspects=aspects)
    rtnval = (client, session)
    return rtnval


def _assert_conforms(session: SpecDrivenSession) -> None:
    """
        Assert that every recorded request matched its spec operation.

        :param session: The spec-driven session.

        :returns: ``None``.
    """
    assert session.violations == [], session.violations
    return


def _example(path: str, method: str, status: int):
    """
        Read a response example from the spec.

        :param path: The spec path template.
        :param method: The HTTP method.
        :param status: The response status.

        :returns: The example value.
    """
    spec = load_spec()
    rtnval = response_example(spec, spec["paths"][path][method], status)
    return rtnval


def _problem(status: int, title: str, detail: str) -> dict:
    """
        Build an RFC 9457 ``ErrorResponse`` body.

        :param status: The HTTP status.
        :param title: The problem title.
        :param detail: The problem detail.

        :returns: The problem body.
    """
    rtnval = {"title": title, "status": status, "detail": detail}
    return rtnval


# ----------------------------------------------------------------------
# Catalog
# ----------------------------------------------------------------------

def test_contract_list_gpu_types():
    """
        ``list_gpu_types`` calls ``listGpuTypes`` and parses the v2
        ``GpuType`` example.
    """
    client, session = _contract_client()
    gpu_types = client.list_gpu_types()

    _assert_conforms(session)
    assert session.operation_ids() == ["listGpuTypes"]
    assert gpu_types[0].gpu_type_id == _SPEC_GPU
    assert gpu_types[0].display_name == "RTX 4090"
    assert gpu_types[0].memory_gb == 24
    assert gpu_types[0].offers_secure_cloud is True
    assert gpu_types[0].offers_community_cloud is True


def test_contract_list_data_centers():
    """
        ``list_data_centers`` calls ``listDataCenters`` and parses the v2
        ``DataCenter`` example.
    """
    client, session = _contract_client()
    data_centers = client.list_data_centers()

    _assert_conforms(session)
    assert session.operation_ids() == ["listDataCenters"]
    assert data_centers[0].data_center_id == "US-KS-2"
    assert data_centers[0].region == "NORTH_AMERICA"
    assert data_centers[0].global_network is True
    assert "HIGH_PERFORMANCE" in data_centers[0].network_volume_types
    assert data_centers[0].secure_cloud is None


# ----------------------------------------------------------------------
# Templates
# ----------------------------------------------------------------------

def test_contract_list_pod_templates():
    """
        ``list_pod_templates`` calls ``listTemplates`` with v2 paging
        parameters and parses the v2 ``Template`` example.
    """
    client, session = _contract_client(page_size=50)
    templates = client.list_pod_templates()

    _assert_conforms(session)
    assert session.operation_ids() == ["listTemplates"]
    assert session.calls[0].params == {"limit": "50"}
    expected = _example("/v2/templates", "get", 200)["templates"][0]
    assert templates[0].template_id == expected["id"]
    assert templates[0].image_name == expected["image"]
    assert templates[0].container_disk_gb == expected["disk"]


def test_contract_create_pod_template_sends_v2_body():
    """
        ``create_pod_template`` looks the name up, then POSTs a body that
        validates against ``CreateTemplateRequest`` and parses the 201
        ``Template``.
    """
    client, session = _contract_client()
    spec = RunpodPodTemplateSpec(name="ccai-trainer", image_name="img:2",
                                 container_disk_gb=30,
                                 container_start_command="bash start.sh")
    template = client.create_pod_template(spec=spec)

    _assert_conforms(session)
    assert session.operation_ids() == ["listTemplates", "createTemplate"]
    assert session.calls[1].body == {"name": "ccai-trainer", "image": "img:2",
                                     "disk": 30, "args": "bash start.sh"}
    assert template.template_id == _example("/v2/templates", "post", 201)["id"]


def test_contract_create_pod_template_is_idempotent_on_name():
    """
        An existing template with the same name is returned without a POST.
    """
    client, session = _contract_client()
    existing = _example("/v2/templates", "get", 200)["templates"][0]
    spec = RunpodPodTemplateSpec(name=existing["name"],
                                 image_name=existing["image"])
    template = client.create_pod_template(spec=spec)

    _assert_conforms(session)
    assert session.operation_ids() == ["listTemplates"]
    assert template.template_id == existing["id"]


def test_contract_delete_pod_template():
    """
        ``delete_pod_template`` calls ``deleteTemplate`` (204); a 404 is a
        no-op.
    """
    client, session = _contract_client()
    session.answer(operation_id="deleteTemplate", status=404,
                   body=_problem(404, "Not Found", "No such template."))
    client.delete_pod_template(template_id="t-1")
    client.delete_pod_template(template_id="t-2")

    _assert_conforms(session)
    assert session.operation_ids() == ["deleteTemplate", "deleteTemplate"]
    assert session.calls[1].path == "/v2/templates/t-2"


# ----------------------------------------------------------------------
# Network volumes
# ----------------------------------------------------------------------

def test_contract_list_network_volumes():
    """
        ``list_network_volumes`` calls ``listNetworkVolumes`` and reads
        ``dataCenter`` / ``type``.
    """
    client, session = _contract_client()
    volumes = client.list_network_volumes()

    _assert_conforms(session)
    assert session.operation_ids() == ["listNetworkVolumes"]
    assert volumes[0].data_center_id == "US-KS-2"
    assert volumes[0].volume_type == "HIGH_PERFORMANCE"


def test_contract_create_network_volume_sends_v2_body():
    """
        ``create_network_volume`` POSTs a ``CreateNetworkVolumeRequest``
        (``dataCenter``, not v1 ``dataCenterId``).
    """
    client, session = _contract_client()
    spec = RunpodNetworkVolumeSpec(name="ccai-data", size_gb=50,
                                   data_center_id="US-KS-2",
                                   volume_type="STANDARD")
    volume = client.create_network_volume(spec=spec)

    _assert_conforms(session)
    assert session.operation_ids() == ["listNetworkVolumes",
                                       "createNetworkVolume"]
    assert session.calls[1].body == {"name": "ccai-data", "size": 50,
                                     "dataCenter": "US-KS-2",
                                     "type": "STANDARD"}
    expected = _example("/v2/network-volumes", "post", 201)
    assert volume.volume_id == expected["id"]


def test_contract_create_network_volume_is_idempotent():
    """
        A volume with the same name and data center is returned without a
        POST.
    """
    client, session = _contract_client()
    spec = RunpodNetworkVolumeSpec(name="training-dataset", size_gb=100,
                                   data_center_id="US-KS-2")
    volume = client.create_network_volume(spec=spec)

    _assert_conforms(session)
    assert session.operation_ids() == ["listNetworkVolumes"]
    assert volume.volume_id == "2q9m7x4c"


def test_contract_delete_network_volume():
    """
        ``delete_network_volume`` calls ``deleteNetworkVolume`` at the v2
        ``network-volumes`` path.
    """
    client, session = _contract_client()
    client.delete_network_volume(volume_id="2q9m7x4c")

    _assert_conforms(session)
    assert session.calls[0].path == "/v2/network-volumes/2q9m7x4c"
    assert session.calls[0].status == 204


# ----------------------------------------------------------------------
# Pods
# ----------------------------------------------------------------------

def test_contract_launch_pod_sends_nested_create_body():
    """
        ``launch_pod`` checks the GPU catalog, then POSTs a body that
        validates against ``CreatePodRequest`` (nested ``gpu``, ``image``,
        ``disk``, ``cloud``, ``mounts``, ``args``) and parses the 201 pod.
    """
    client, session = _contract_client()
    spec = RunpodPodLaunchSpec(name="ccai-pod", gpu_type_id=_SPEC_GPU,
                               gpu_count=2, image_name="img:1",
                               container_disk_gb=40,
                               volume_mounts=["2q9m7x4c"],
                               env={"A": "1"},
                               container_start_command="bash run.sh",
                               data_center_ids=["US-KS-2"],
                               cloud_type=RunpodCloudType.COMMUNITY)
    pod = client.launch_pod(spec=spec)

    _assert_conforms(session)
    assert session.operation_ids() == ["listGpuTypes", "createPod"]
    assert session.calls[1].body == {
        "name": "ccai-pod",
        "gpu": {"id": _SPEC_GPU, "count": 2},
        "disk": 40,
        "cloud": "COMMUNITY",
        "startSsh": True,
        "image": "img:1",
        "mounts": {"network": [{"volumeId": "2q9m7x4c", "path": "/workspace"}]},
        "ports": ["8888/http", "22/tcp"],
        "env": {"A": "1"},
        "args": "bash run.sh",
        "dataCenterIds": ["US-KS-2"],
    }
    assert pod.pod_id == _example("/v2/pods", "post", 201)["id"]


def test_contract_launch_pod_from_template():
    """
        A template-based launch sends ``templateId`` without ``image``.
    """
    client, session = _contract_client()
    spec = RunpodPodLaunchSpec(name="ccai-pod", gpu_type_id=_SPEC_GPU,
                               template_id="9x4m2p7v", ports=[])
    client.launch_pod(spec=spec)

    _assert_conforms(session)
    body = session.calls[1].body
    assert body["templateId"] == "9x4m2p7v"
    assert "image" not in body
    assert "ports" not in body


def test_contract_launch_pod_queued_answer_is_an_error():
    """
        A ``202`` (queued pod) answer is not a created pod: this client never
        sends ``queue``, so the status is reported as an error.
    """
    client, session = _contract_client()
    queued = _example("/v2/pods", "post", 202)
    session.answer(operation_id="createPod", status=202, body=queued)
    spec = RunpodPodLaunchSpec(name="ccai-pod", gpu_type_id=_SPEC_GPU,
                               image_name="img:1")
    with testbase.raises(RunpodError):
        client.launch_pod(spec=spec)


def test_contract_get_pod_maps_v2_pod():
    """
        ``get_pod`` reads ``status``, ``gpu``, ``image``, ``runtime.ports``
        and ``ssh`` from the v2 ``Pod`` example.
    """
    client, session = _contract_client()
    pod = client.get_pod(pod_id=_SPEC_POD_ID)

    _assert_conforms(session)
    assert session.operation_ids() == ["getPod"]
    assert pod.status == "RUNNING"
    assert pod.desired_status == "RUNNING"
    assert pod.is_running is True
    assert pod.gpu_type_id == _SPEC_GPU
    assert pod.gpu_count == 1
    assert pod.image_name.startswith("runpod/pytorch")
    assert pod.public_ip == "195.26.233.3"
    assert [(port.private_port, port.public_port) for port in pod.ports] == [(22, 34446)]
    assert pod.ssh_endpoint == "ssh://root@195.26.233.3:34446"
    assert pod.data_center_id == "US-KS-2"


def test_contract_list_pods_follows_pagination():
    """
        ``list_pods`` follows ``pagination.nextCursor`` with the ``cursor``
        query parameter until ``hasNextPage`` is false.
    """
    client, session = _contract_client(page_size=1)
    pod = _example("/v2/pods", "get", 200)["pods"][0]
    first = {"pods": [dict(pod, id="p-1")],
             "pagination": {"nextCursor": "c-2", "hasNextPage": True}}
    second = {"pods": [dict(pod, id="p-2")],
              "pagination": {"nextCursor": None, "hasNextPage": False}}
    session.answer(operation_id="listPods", status=200, body=first)
    session.answer(operation_id="listPods", status=200, body=second)

    pods = client.list_pods()

    _assert_conforms(session)
    assert [item.pod_id for item in pods] == ["p-1", "p-2"]
    assert session.calls[0].params == {"limit": "1"}
    assert session.calls[1].params == {"limit": "1", "cursor": "c-2"}


def test_contract_list_pods_rejects_unwrapped_array():
    """
        MYT-613: a list body that is not the v2 ``{"pods": [...]}`` object
        (for example a v1-style bare array) raises instead of returning [].
    """
    client, session = _contract_client()
    session.answer(operation_id="listPods", status=200,
                   body=[{"id": "pod1"}, {"id": "pod2"}])
    with testbase.raises(RunpodError):
        client.list_pods()


def test_contract_start_and_stop_use_pod_action():
    """
        ``start_pod`` / ``stop_pod`` POST ``{"action": ...}`` to
        ``/v2/pods/{id}/action`` and parse the returned pod.
    """
    client, session = _contract_client()
    started = client.start_pod(pod_id=_SPEC_POD_ID)
    client.stop_pod(pod_id=_SPEC_POD_ID)

    _assert_conforms(session)
    assert session.operation_ids() == ["podAction", "podAction"]
    assert session.calls[0].body == {"action": "start"}
    assert session.calls[1].body == {"action": "stop"}
    assert session.calls[0].path == "/v2/pods/{}/action".format(_SPEC_POD_ID)
    assert started.pod_id == _SPEC_POD_ID


def test_contract_terminate_pod():
    """
        ``terminate_pod`` calls ``deletePod`` (204); a 404 is a no-op.
    """
    client, session = _contract_client()
    client.terminate_pod(pod_id=_SPEC_POD_ID)
    session.answer(operation_id="deletePod", status=404,
                   body=_problem(404, "Not Found", "The requested Pod does not exist."))
    client.terminate_pod(pod_id=_SPEC_POD_ID)

    _assert_conforms(session)
    assert session.operation_ids() == ["deletePod", "deletePod"]


def test_contract_problem_response_is_reported():
    """
        A v2 RFC 9457 problem answer raises :class:`RunpodError` carrying the
        detail; 401/403 raise :class:`RunpodAuthenticationError`.
    """
    client, session = _contract_client()
    session.answer(operation_id="getPod", status=404,
                   body=_problem(404, "Not Found", "The requested Pod does not exist."))
    session.answer(operation_id="getPod", status=403,
                   body=_problem(403, "Forbidden", "No access."))

    try:
        client.get_pod(pod_id="missing")
        raised = None
    except RunpodError as xcpt:
        raised = xcpt
    assert raised is not None
    assert "The requested Pod does not exist." in str(raised)

    with testbase.raises(RunpodAuthenticationError):
        client.get_pod(pod_id="forbidden")


# ----------------------------------------------------------------------
# Waiter (MYT-614)
# ----------------------------------------------------------------------

def _pod_with_status(status: str) -> dict:
    """
        Copy the spec's pod example with another status.

        :param status: The v2 ``PodStatus`` value.

        :returns: The pod body.
    """
    pod = dict(_example("/v2/pods/{id}", "get", 200))
    pod["status"] = status
    if status != "RUNNING":
        pod["runtime"] = None
    rtnval = pod
    return rtnval


def test_contract_waiter_waits_through_provisioning_and_starting():
    """
        ``wait_until_running`` keeps polling through ``PROVISIONING``,
        ``STARTING`` and ``EXITED`` and returns on the actual ``RUNNING``.
    """
    client, session = _contract_client(pod_poll_interval_seconds=0.0,
                                       pod_running_timeout_seconds=5.0)
    for status in ("PROVISIONING", "STARTING", "EXITED", "RUNNING"):
        session.answer(operation_id="getPod", status=200,
                       body=_pod_with_status(status))

    pod = client.wait_until_running(pod_id=_SPEC_POD_ID)

    _assert_conforms(session)
    assert len(session.calls) == 4
    assert pod.is_running is True
    assert pod.public_ip == "195.26.233.3"


def test_contract_waiter_fails_on_error_status():
    """
        ``ERROR`` (an unrecoverable container state) ends the wait with
        :class:`RunpodPodFailedError`.
    """
    client, session = _contract_client(pod_poll_interval_seconds=0.0,
                                       pod_running_timeout_seconds=5.0)
    session.answer(operation_id="getPod", status=200,
                   body=_pod_with_status("STARTING"))
    session.answer(operation_id="getPod", status=200,
                   body=_pod_with_status("ERROR"))

    with testbase.raises(RunpodPodFailedError):
        client.wait_until_running(pod_id=_SPEC_POD_ID)


# ----------------------------------------------------------------------
# Tags
# ----------------------------------------------------------------------

def test_contract_apply_tags_attaches_existing_and_creates_missing():
    """
        ``apply_tags`` reads the pod's attached tags, attaches the existing
        ``env=dev`` tag and creates ``team=ml`` already attached.
    """
    client, session = _contract_client()
    client.apply_tags(resource_type="pods", resource_id=_SPEC_POD_ID,
                      tags={"env": "dev", "team": "ml"})

    _assert_conforms(session)
    assert session.operation_ids() == ["getPod", "listTags",
                                       "attachTagResource", "createTag"]
    tag_id = _example("/v2/tags", "get", 200)["tags"][0]["id"]
    assert session.calls[2].path == "/v2/tags/{}/resources/POD/{}".format(
        tag_id, _SPEC_POD_ID)
    assert session.calls[3].body == {
        "key": "team", "value": "ml",
        "resources": [{"id": _SPEC_POD_ID, "type": "POD"}]}


def test_contract_apply_tags_replaces_value_of_same_key():
    """
        A tag attached with the same key and another value is detached; a
        tag already attached with the requested value is left alone.
    """
    client, session = _contract_client()
    volume = dict(_example("/v2/network-volumes/{id}", "get", 200))
    volume["tags"] = [{"id": "t-old", "key": "env", "value": "prod"},
                      {"id": "t-keep", "key": "owner", "value": "ccai"}]
    session.answer(operation_id="getNetworkVolume", status=200, body=volume)

    client.apply_tags(resource_type="networkvolumes",
                      resource_id=volume["id"],
                      tags={"env": "dev", "owner": "ccai"})

    _assert_conforms(session)
    assert session.operation_ids() == ["getNetworkVolume",
                                       "detachTagResource", "listTags",
                                       "attachTagResource"]
    assert session.calls[1].path == "/v2/tags/t-old/resources/NETWORK_VOLUME/{}".format(
        volume["id"])


def test_contract_apply_tags_to_template_is_not_implemented():
    """
        REST v2 cannot tag pod templates: ``apply_tags`` raises
        :class:`NotImplementedError` naming the reason, without a call.
    """
    client, session = _contract_client()
    try:
        client.apply_tags(resource_type="templates", resource_id="t-1",
                          tags={"a": "b"})
        raised = None
    except NotImplementedError as xcpt:
        raised = xcpt

    assert raised is not None
    assert "NETWORK_VOLUME" in str(raised)
    assert session.calls == []
