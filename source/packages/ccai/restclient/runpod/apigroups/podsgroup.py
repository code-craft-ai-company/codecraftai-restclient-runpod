"""
    .. module:: podsgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`PodsGroup` api group
                   exposing the RunPod REST v2 pod-lifecycle endpoints.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import Any, Dict, List, Optional

from ccai.errors.exceptions import SemanticError

from ccai.restclient.base.restapigroup import RestApiGroup

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.apigroups.groupsupport import (
    compose_leaf, iter_cursor_pages, parse_object, require_identifier,
    require_status, resolve_aspects
)
from ccai.restclient.runpod.model.runpodpod import RunpodPod
from ccai.restclient.runpod.specs.runpodpodlaunchspec import (
    RunpodPodLaunchSpec
)


class PodsGroup(RestApiGroup):
    """
        :class:`PodsGroup` exposes the RunPod REST v2 pod-lifecycle
        endpoints — launch (``POST /v2/pods``), get, cursor-paged list,
        start / stop (``POST /v2/pods/{id}/action``), and idempotent
        terminate (``DELETE /v2/pods/{id}``).
    """

    BASE_LEAF = "/v2"

    def launch(self, *, spec: RunpodPodLaunchSpec,
               aspects: Optional[AspectsRunpod] = None) -> RunpodPod:
        """
            Launch a new pod from a :class:`RunpodPodLaunchSpec`.

            :param spec: The pod launch specification.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A :class:`RunpodPod` record.

            :raises: :class:`SemanticError` when ``spec`` is ``None``;
                :class:`RunpodError` on any status other than ``201``
                (a ``202`` queued pod is only returned for a request that
                carries ``queue``, which this client never sends).
        """
        if spec is None:
            raise SemanticError("PodsGroup.launch requires a spec.")

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["pods"])
        response = client.request(method="POST", leaf=leaf,
                                  json_body=spec.to_payload(),
                                  aspects=aspects)
        require_status(response=response, expected=(201,),
                       action="launch pod")

        rtnval = RunpodPod.from_dict(parse_object(response=response,
                                                  action="launch pod"))
        return rtnval

    def get(self, *, pod_id: str,
            aspects: Optional[AspectsRunpod] = None) -> RunpodPod:
        """
            Retrieve a single pod's current state.

            :param pod_id: The pod identifier.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A :class:`RunpodPod` record.

            :raises: :class:`SemanticError` when ``pod_id`` is empty
                or a dot segment.
        """
        self._require_pod_id(pod_id=pod_id)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["pods", pod_id])
        response = client.request(method="GET", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(200,), action="get pod")

        rtnval = RunpodPod.from_dict(parse_object(response=response,
                                                  action="get pod"))
        return rtnval

    def list(self, *,
             aspects: Optional[AspectsRunpod] = None) -> List[RunpodPod]:
        """
            List every pod, following ``pagination.nextCursor`` until
            ``pagination.hasNextPage`` is ``false``.

            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A list of :class:`RunpodPod` records.

            :raises: :class:`RunpodError` when a page is not a REST v2 pod
                list (``{"pods": [...], "pagination": {...}}``).
        """
        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["pods"])

        def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
            params: Dict[str, str] = {"limit": str(aspects.page_size)}
            if cursor is not None:
                params["cursor"] = cursor
            response = client.request(method="GET", leaf=leaf,
                                      params=params, aspects=aspects)
            require_status(response=response, expected=(200,),
                           action="list pods")
            page = parse_object(response=response, action="list pods")
            return page

        rtnval: List[RunpodPod] = []
        for entry in iter_cursor_pages(fetch_page=fetch_page,
                                       items_field="pods",
                                       action="list pods"):
            rtnval.append(RunpodPod.from_dict(entry))

        return rtnval

    def start(self, *, pod_id: str,
              aspects: Optional[AspectsRunpod] = None) -> RunpodPod:
        """
            Start a stopped pod (``{"action": "start"}``).

            :param pod_id: The pod identifier.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: The updated :class:`RunpodPod` record.

            :raises: :class:`SemanticError` when ``pod_id`` is empty
                or a dot segment.
        """
        rtnval = self._action(pod_id=pod_id, action="start",
                              aspects=aspects)
        return rtnval

    def stop(self, *, pod_id: str,
             aspects: Optional[AspectsRunpod] = None) -> RunpodPod:
        """
            Stop a running pod (``{"action": "stop"}``).

            :param pod_id: The pod identifier.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: The updated :class:`RunpodPod` record.

            :raises: :class:`SemanticError` when ``pod_id`` is empty
                or a dot segment.
        """
        rtnval = self._action(pod_id=pod_id, action="stop",
                              aspects=aspects)
        return rtnval

    def terminate(self, *, pod_id: str,
                  aspects: Optional[AspectsRunpod] = None) -> None:
        """
            Terminate a pod. Terminating an already-terminated pod is a
            no-op.

            :param pod_id: The pod identifier.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``pod_id`` is empty
                or a dot segment.
        """
        self._require_pod_id(pod_id=pod_id)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["pods", pod_id])
        response = client.request(method="DELETE", leaf=leaf, aspects=aspects)

        if response.status_code == 404:
            return

        require_status(response=response, expected=(204,),
                       action="terminate pod")
        return

    def _action(self, *, pod_id: str, action: str,
                aspects: Optional[AspectsRunpod]) -> RunpodPod:
        """
            POST a pod state transition to ``/v2/pods/{id}/action``.

            :param pod_id: The pod identifier.
            :param action: The REST v2 ``PodAction`` (``start`` / ``stop``).
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: The updated :class:`RunpodPod` record.
        """
        self._require_pod_id(pod_id=pod_id)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF,
                            parts=["pods", pod_id, "action"])
        response = client.request(method="POST", leaf=leaf,
                                  json_body={"action": action},
                                  aspects=aspects)
        action_text = "{} pod".format(action)
        require_status(response=response, expected=(200,),
                       action=action_text)

        rtnval = RunpodPod.from_dict(parse_object(response=response,
                                                  action=action_text))
        return rtnval

    def _require_pod_id(self, *, pod_id: str) -> None:
        """
            Validate a pod identifier argument.

            :param pod_id: The pod identifier to check.

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``pod_id`` is empty.
        """
        require_identifier(name="pod_id", value=pod_id)
        return


__all__ = ["PodsGroup"]
