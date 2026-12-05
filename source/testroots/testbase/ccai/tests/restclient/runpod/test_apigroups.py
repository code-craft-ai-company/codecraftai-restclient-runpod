"""
    .. module:: test_apigroups
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Example-based tests for the RunPod REST v2 api groups —
                   idempotent template / volume create, pod launch +
                   terminate, secure vs community selection, tagging, and
                   waiter behaviour.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from ccai import testbase


import requests_mock as rm_module

from requests.exceptions import ConnectTimeout, ReadTimeout

from ccai.errors.exceptions import SemanticError

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.enums.runpodcloudtype import RunpodCloudType
from ccai.restclient.runpod.exceptions.runpoderrors import (
    RunpodAcceleratorNotAvailableError, RunpodCapacityUnavailableError,
    RunpodPodFailedError
)
from ccai.restclient.runpod.specs.runpodpodlaunchspec import (
    RunpodPodLaunchSpec
)
from ccai.restclient.runpod.specs.runpodnetworkvolumespec import (
    RunpodNetworkVolumeSpec
)
from ccai.restclient.runpod.specs.runpodpodtemplatespec import (
    RunpodPodTemplateSpec
)

from .testsupport import BASE_URL, LAST_PAGE, make_client


_GPU_CATALOG = {"gpus": [
    {"id": "NVIDIA A100", "name": "A100", "memory": 80,
     "secure": True, "community": True},
    {"id": "NVIDIA L4", "name": "L4", "memory": 24,
     "secure": False, "community": True},
]}


def test_list_gpu_types_parses_records():
    """
        ``list_gpu_types`` parses every catalog entry.
    """
    client = make_client()
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/gpus".format(BASE_URL), json=_GPU_CATALOG)
        gpu_types = client.list_gpu_types()
    assert len(gpu_types) == 2
    assert gpu_types[0].gpu_type_id == "NVIDIA A100"
    assert gpu_types[0].memory_gb == 80


def test_list_data_centers_parses_records():
    """
        ``list_data_centers`` parses every catalog entry.
    """
    client = make_client()
    body = {"dataCenters": [{"id": "US-CA-1", "name": "California",
                             "region": "NORTH_AMERICA",
                             "globalNetwork": False,
                             "networkVolumeTypes": ["STANDARD"],
                             "compliance": []}]}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/datacenters".format(BASE_URL), json=body)
        data_centers = client.list_data_centers()
    assert len(data_centers) == 1
    assert data_centers[0].region == "NORTH_AMERICA"


def test_create_pod_template_idempotent_on_name():
    """
        Creating a template whose name already exists returns the existing
        template and issues no POST.
    """
    client = make_client()
    existing = {"templates": [{"id": "t-1", "name": "trainer",
                               "image": "img:1"}],
                "pagination": LAST_PAGE}
    spec = RunpodPodTemplateSpec(name="trainer", image_name="img:1")
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/templates".format(BASE_URL), json=existing)
        post = mock.post("{}/v2/templates".format(BASE_URL), json={},
                         status_code=201)
        template = client.create_pod_template(spec=spec)
        assert post.call_count == 0
    assert template.template_id == "t-1"


def test_create_pod_template_posts_when_absent():
    """
        Creating a new template issues a POST and returns the created
        record.
    """
    client = make_client()
    spec = RunpodPodTemplateSpec(name="fresh", image_name="img:2")
    created = {"id": "t-9", "name": "fresh", "image": "img:2"}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/templates".format(BASE_URL),
                 json={"templates": [], "pagination": LAST_PAGE})
        post = mock.post("{}/v2/templates".format(BASE_URL), json=created,
                         status_code=201)
        template = client.create_pod_template(spec=spec)
        assert post.call_count == 1
    assert template.template_id == "t-9"


def test_delete_pod_template_unknown_id_is_noop():
    """
        Deleting an unknown template id succeeds as a no-op.
    """
    client = make_client()
    with rm_module.Mocker() as mock:
        mock.delete("{}/v2/templates/t-x".format(BASE_URL), status_code=404)
        client.delete_pod_template(template_id="t-x")


def test_create_network_volume_idempotent_on_name_and_dc():
    """
        Creating a volume whose name + data center already exist returns the
        existing volume and issues no POST.
    """
    client = make_client()
    existing = {"networkVolumes": [{"id": "v-1", "name": "data", "size": 100,
                                    "dataCenter": "US-CA-1",
                                    "type": "STANDARD"}],
                "pagination": LAST_PAGE}
    spec = RunpodNetworkVolumeSpec(name="data", size_gb=100,
                                   data_center_id="US-CA-1")
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/network-volumes".format(BASE_URL), json=existing)
        post = mock.post("{}/v2/network-volumes".format(BASE_URL), json={},
                         status_code=201)
        volume = client.create_network_volume(spec=spec)
        assert post.call_count == 0
    assert volume.volume_id == "v-1"


def test_launch_pod_secure_happy_path():
    """
        A Secure Cloud launch against an available GPU type POSTs the pod.
    """
    client = make_client()
    spec = RunpodPodLaunchSpec(name="p1", gpu_type_id="NVIDIA A100",
                               template_id="t-1",
                               cloud_type=RunpodCloudType.SECURE)
    created = {"id": "pod-1", "name": "p1", "status": "PROVISIONING"}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/gpus".format(BASE_URL), json=_GPU_CATALOG)
        mock.post("{}/v2/pods".format(BASE_URL), json=created,
                  status_code=201)
        pod = client.launch_pod(spec=spec)
    assert pod.pod_id == "pod-1"


def test_launch_pod_unavailable_gpu_raises():
    """
        Launching against a GPU type absent from the catalog raises
        RunpodAcceleratorNotAvailableError.
    """
    client = make_client()
    spec = RunpodPodLaunchSpec(name="p1", gpu_type_id="NVIDIA H999",
                               template_id="t-1")
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/gpus".format(BASE_URL), json=_GPU_CATALOG)
        with testbase.raises(RunpodAcceleratorNotAvailableError):
            client.launch_pod(spec=spec)


def test_launch_pod_secure_capacity_unavailable_raises():
    """
        A Secure Cloud launch against a GPU type with no Secure capacity
        raises RunpodCapacityUnavailableError.
    """
    client = make_client()
    spec = RunpodPodLaunchSpec(name="p1", gpu_type_id="NVIDIA L4",
                               template_id="t-1",
                               cloud_type=RunpodCloudType.SECURE)
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/gpus".format(BASE_URL), json=_GPU_CATALOG)
        with testbase.raises(RunpodCapacityUnavailableError):
            client.launch_pod(spec=spec)


def test_launch_pod_community_succeeds_for_community_only_gpu():
    """
        A Community Cloud launch against a community-only GPU type POSTs the
        pod.
    """
    client = make_client()
    spec = RunpodPodLaunchSpec(name="p1", gpu_type_id="NVIDIA L4",
                               template_id="t-1",
                               cloud_type=RunpodCloudType.COMMUNITY)
    created = {"id": "pod-2", "name": "p1", "status": "PROVISIONING"}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/catalog/gpus".format(BASE_URL), json=_GPU_CATALOG)
        mock.post("{}/v2/pods".format(BASE_URL), json=created,
                  status_code=201)
        pod = client.launch_pod(spec=spec)
    assert pod.pod_id == "pod-2"


def test_launch_spec_rejects_bad_cloud_type():
    """
        An unrecognised cloud_type raises SemanticError at spec construction.
    """
    with testbase.raises(SemanticError):
        RunpodPodLaunchSpec(name="p", gpu_type_id="g", cloud_type="HYBRID")


def test_launch_spec_requires_image_or_template():
    """
        REST v2 needs ``image`` unless ``templateId`` is sent: a spec with
        neither raises SemanticError at construction.
    """
    with testbase.raises(SemanticError):
        RunpodPodLaunchSpec(name="p", gpu_type_id="g")


def test_launch_spec_requires_paths_for_several_volumes():
    """
        REST v2 network mounts need a path; several volumes without explicit
        paths raise SemanticError at construction.
    """
    with testbase.raises(SemanticError):
        RunpodPodLaunchSpec(name="p", gpu_type_id="g", image_name="i",
                            volume_mounts=["v-1", "v-2"])

    spec = RunpodPodLaunchSpec(name="p", gpu_type_id="g", image_name="i",
                               volume_mounts=["v-1", "v-2"],
                               volume_mount_paths={"v-1": "/data",
                                                   "v-2": "/models"})
    assert spec.to_payload()["mounts"] == {"network": [
        {"volumeId": "v-1", "path": "/data"},
        {"volumeId": "v-2", "path": "/models"}]}


def test_terminate_pod_already_terminated_is_noop():
    """
        Terminating an already-terminated pod succeeds as a no-op.
    """
    client = make_client()
    with rm_module.Mocker() as mock:
        mock.delete("{}/v2/pods/pod-x".format(BASE_URL), status_code=404)
        client.terminate_pod(pod_id="pod-x")


def test_start_and_stop_pod_return_updated_record():
    """
        ``start_pod`` / ``stop_pod`` POST the v2 pod action and parse the
        updated pod.
    """
    client = make_client()
    responses = [{"json": {"id": "pod-1", "status": "STARTING"}},
                 {"json": {"id": "pod-1", "status": "EXITED"}}]
    with rm_module.Mocker() as mock:
        action = mock.post("{}/v2/pods/pod-1/action".format(BASE_URL),
                           responses)
        started = client.start_pod(pod_id="pod-1")
        stopped = client.stop_pod(pod_id="pod-1")
        bodies = [request.json() for request in action.request_history]
    assert bodies == [{"action": "start"}, {"action": "stop"}]
    assert started.status == "STARTING"
    assert stopped.status == "EXITED"
    assert stopped.desired_status == "EXITED"


def test_apply_tags_creates_attached_tag():
    """
        ``apply_tags`` creates a missing ``{key, value}`` tag already attached
        to the resource.
    """
    client = make_client()
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod-1".format(BASE_URL),
                 json={"id": "pod-1", "tags": []})
        mock.get("{}/v2/tags".format(BASE_URL),
                 json={"tags": [], "pagination": LAST_PAGE})
        post = mock.post("{}/v2/tags".format(BASE_URL), status_code=201,
                         json={"id": "t-1", "key": "run", "value": "r1"})
        client.apply_tags(resource_type="pods", resource_id="pod-1",
                          tags={"run": "r1"})
        assert post.call_count == 1
        assert post.last_request.json() == {
            "key": "run", "value": "r1",
            "resources": [{"id": "pod-1", "type": "POD"}]}


def test_apply_tags_rejects_bad_resource_type():
    """
        ``apply_tags`` with an unsupported resource type raises
        SemanticError.
    """
    client = make_client()
    with testbase.raises(SemanticError):
        client.apply_tags(resource_type="widgets", resource_id="x",
                          tags={})


def test_wait_until_running_returns_when_running():
    """
        ``wait_until_running`` returns the pod once it is RUNNING.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_poll_interval_seconds=0.0,
                            pod_running_timeout_seconds=5.0)
    responses = [{"json": {"id": "pod-1", "status": "PROVISIONING"}},
                 {"json": {"id": "pod-1", "status": "RUNNING"}}]
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod-1".format(BASE_URL), responses)
        pod = client.wait_until_running(pod_id="pod-1", aspects=aspects)
    assert pod.is_running is True


def test_wait_until_running_raises_on_failed_state():
    """
        ``wait_until_running`` raises RunpodPodFailedError on a terminal
        failed state.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_poll_interval_seconds=0.0)
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod-1".format(BASE_URL),
                 json={"id": "pod-1", "status": "ERROR"})
        with testbase.raises(RunpodPodFailedError):
            client.wait_until_running(pod_id="pod-1", aspects=aspects)


def test_wait_until_running_times_out():
    """
        ``wait_until_running`` raises TimeoutError when the budget elapses.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_poll_interval_seconds=0.0,
                            pod_running_timeout_seconds=0.0)
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod-1".format(BASE_URL),
                 json={"id": "pod-1", "status": "PROVISIONING"})
        with testbase.raises(TimeoutError):
            client.wait_until_running(pod_id="pod-1", aspects=aspects)


def test_wait_until_running_starting_pod_is_not_ready():
    """
        MYT-614: a just-created pod (actual status STARTING, no runtime) is
        not returned as running; the waiter keeps polling until its budget
        elapses.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_running_timeout_seconds=0.2,
                            pod_poll_interval_seconds=0.05)
    body = {"id": "pod1", "name": "a", "status": "STARTING",
            "runtime": None}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod1".format(BASE_URL), json=body)
        with testbase.raises(TimeoutError):
            client.wait_until_running(pod_id="pod1", aspects=aspects)


def test_wait_until_running_repeats_poll_after_allowed_connection_failure():
    """
        D31: a poll that fails while connecting (allowed by the default
        aspects) is a missed poll; the waiter polls again.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_poll_interval_seconds=0.0,
                            pod_running_timeout_seconds=5.0)
    responses = [{"exc": ConnectTimeout("connect timed out")},
                 {"json": {"id": "pod-1", "status": "RUNNING"}}]
    with rm_module.Mocker() as mock:
        poll = mock.get("{}/v2/pods/pod-1".format(BASE_URL), responses)
        pod = client.wait_until_running(pod_id="pod-1", aspects=aspects)
        assert poll.call_count == 2
    assert pod.is_running is True


def test_wait_until_running_propagates_disallowed_failure():
    """
        D31: a poll failure the caller's aspects do not allow (a read
        timeout by default) propagates.
    """
    client = make_client()
    aspects = AspectsRunpod(pod_poll_interval_seconds=0.0,
                            pod_running_timeout_seconds=5.0)
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod-1".format(BASE_URL),
                 exc=ReadTimeout("read timed out"))
        with testbase.raises(ReadTimeout):
            client.wait_until_running(pod_id="pod-1", aspects=aspects)
