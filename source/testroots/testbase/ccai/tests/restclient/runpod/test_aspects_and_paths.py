"""
    .. module:: test_aspects_and_paths
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Regression tests for the constructor-aspects default
                   (MYT-453) and percent-encoded resource path segments
                   (MYT-802) of the RunPod REST client.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


import urllib.parse

from ccai import testbase


import requests_mock as rm_module

from ccai.errors.exceptions import SemanticError

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.runpodclient import RunpodClient
from ccai.restclient.runpod.specs.runpodnetworkvolumespec import (
    RunpodNetworkVolumeSpec
)

from .testsupport import BASE_URL, LAST_PAGE, TEST_HOST, make_credential


_EMPTY_PODS = {"pods": [], "pagination": LAST_PAGE}


def _make_client_with_aspects(aspects: AspectsRunpod) -> RunpodClient:
    """
        Build a :class:`RunpodClient` bound to the test host with default
        aspects supplied at construction time.

        :param aspects: The constructor aspects.

        :returns: A constructed RunPod REST client.
    """
    rtnval = RunpodClient(credential=make_credential(), host=TEST_HOST,
                          aspects=aspects)
    return rtnval


def _sent_query(request) -> dict:
    """
        Decode the query string of a recorded request.

        :param request: A ``requests_mock`` request-history entry.

        :returns: The parsed query dictionary.
    """
    rtnval = urllib.parse.parse_qs(urllib.parse.urlsplit(request.url).query)
    return rtnval


# ----------------------------------------------------------------------
# MYT-453: constructor aspects are the default for every call
# ----------------------------------------------------------------------

def test_facade_call_uses_constructor_aspects():
    """
        A facade call that omits ``aspects`` uses the aspects the client was
        constructed with (page size 7 instead of the module default).
    """
    client = _make_client_with_aspects(AspectsRunpod(page_size=7))
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods".format(BASE_URL), json=_EMPTY_PODS)
        client.list_pods()
        query = _sent_query(mock.request_history[0])

    assert query.get("limit") == ["7"], query


def test_group_call_uses_constructor_aspects():
    """
        An api-group call that omits ``aspects`` also uses the constructor
        aspects.
    """
    client = _make_client_with_aspects(AspectsRunpod(page_size=11))
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/network-volumes".format(BASE_URL),
                 json={"networkVolumes": [], "pagination": LAST_PAGE})
        client.network_volumes.list()
        query = _sent_query(mock.request_history[0])

    assert query.get("limit") == ["11"], query


def test_idempotent_create_lookup_uses_constructor_aspects():
    """
        The existence lookup of an idempotent create uses the constructor
        aspects too.
    """
    client = _make_client_with_aspects(AspectsRunpod(page_size=3))
    spec = RunpodNetworkVolumeSpec(name="vol-a", size_gb=10,
                                   data_center_id="US-CA-1")
    existing = {"id": "nv1", "name": "vol-a", "size": 10,
                "dataCenter": "US-CA-1", "type": "STANDARD"}
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/network-volumes".format(BASE_URL),
                 json={"networkVolumes": [existing], "pagination": LAST_PAGE})
        volume = client.create_network_volume(spec=spec)
        query = _sent_query(mock.request_history[0])

    assert volume.volume_id == "nv1"
    assert query.get("limit") == ["3"], query


def test_explicit_call_aspects_override_constructor_aspects():
    """
        An explicit per-call ``aspects`` argument still wins over the
        constructor aspects.
    """
    client = _make_client_with_aspects(AspectsRunpod(page_size=7))
    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods".format(BASE_URL), json=_EMPTY_PODS)
        client.list_pods(aspects=AspectsRunpod(page_size=2))
        query = _sent_query(mock.request_history[0])

    assert query.get("limit") == ["2"], query


def test_waiter_uses_constructor_aspects():
    """
        ``wait_until_running`` takes its timeout budget from the constructor
        aspects when the call omits ``aspects``.
    """
    client = _make_client_with_aspects(
        AspectsRunpod(pod_running_timeout_seconds=0.0,
                      pod_poll_interval_seconds=0.01))
    poll_count = [0]

    def pod_body(request, context):
        # A zero budget allows exactly one poll; a second poll means the
        # module-default budget (600 s) was used instead.
        poll_count[0] = poll_count[0] + 1
        assert poll_count[0] == 1, "polled again: constructor budget ignored"
        rtnval = {"id": "pod1", "name": "a", "status": "PROVISIONING"}
        return rtnval

    with rm_module.Mocker() as mock:
        mock.get("{}/v2/pods/pod1".format(BASE_URL), json=pod_body)
        with testbase.raises(TimeoutError):
            client.wait_until_running(pod_id="pod1")

    assert poll_count[0] == 1, poll_count


# ----------------------------------------------------------------------
# MYT-802: identifiers stay inside their own path segment
# ----------------------------------------------------------------------

def test_pod_id_is_percent_encoded():
    """
        A pod id holding ``/`` and ``..`` is sent as one percent-encoded
        segment rather than walking to another route.
    """
    client = _make_client_with_aspects(AspectsRunpod())
    with rm_module.Mocker() as mock:
        mock.get(rm_module.ANY, json={"id": "x"})
        client.get_pod(pod_id="x/../../templates/t1")
        sent = mock.request_history[0]

    path = urllib.parse.urlsplit(sent.url).path
    assert path == "/v2/pods/x%2F..%2F..%2Ftemplates%2Ft1", path


def test_lifecycle_and_delete_ids_are_percent_encoded():
    """
        Lifecycle, delete and tag paths percent-encode their identifiers.
    """
    client = _make_client_with_aspects(AspectsRunpod())
    with rm_module.Mocker() as mock:
        mock.post(rm_module.ANY, json={"id": "a?b"})
        mock.delete(rm_module.ANY, status_code=204)
        mock.get(rm_module.ANY, json={"id": "p 1", "tags": [
            {"id": "t1", "key": "k", "value": "v"}]})
        client.stop_pod(pod_id="a?b")
        client.delete_pod_template(template_id="t#1")
        client.delete_network_volume(volume_id="v/1")
        client.apply_tags(resource_type="pods", resource_id="p 1",
                          tags={"k": "v"})
        paths = [urllib.parse.urlsplit(req.url).path
                 for req in mock.request_history]

    assert paths == ["/v2/pods/a%3Fb/action", "/v2/templates/t%231",
                     "/v2/network-volumes/v%2F1", "/v2/pods/p%201"], paths


def test_dot_segment_identifiers_are_rejected():
    """
        ``.`` and ``..`` identifiers are rejected before any request is sent.
    """
    client = _make_client_with_aspects(AspectsRunpod())
    with rm_module.Mocker() as mock:
        with testbase.raises(SemanticError):
            client.get_pod(pod_id="..")
        with testbase.raises(SemanticError):
            client.terminate_pod(pod_id=".")
        with testbase.raises(SemanticError):
            client.delete_pod_template(template_id="..")
        with testbase.raises(SemanticError):
            client.delete_network_volume(volume_id="..")
        with testbase.raises(SemanticError):
            client.apply_tags(resource_type="pods", resource_id="..",
                              tags={})
        call_count = mock.call_count

    assert call_count == 0, call_count
