"""
    .. module:: networkvolumesgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`NetworkVolumesGroup` api
                   group exposing the RunPod network-volume endpoints.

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
from ccai.restclient.runpod.model.runpodnetworkvolume import (
    RunpodNetworkVolume
)
from ccai.restclient.runpod.specs.runpodnetworkvolumespec import (
    RunpodNetworkVolumeSpec
)


class NetworkVolumesGroup(RestApiGroup):
    """
        :class:`NetworkVolumesGroup` exposes the RunPod network-volume
        endpoints — idempotent create, cursor-paged list, and idempotent
        delete.
    """

    BASE_LEAF = "/v2"

    def create(self, *, spec: RunpodNetworkVolumeSpec,
               aspects: Optional[AspectsRunpod] = None) -> RunpodNetworkVolume:
        """
            Create a network volume. An existing volume carrying the same
            name in the same data center is returned unchanged (idempotent
            create).

            :param spec: The :class:`RunpodNetworkVolumeSpec` to realise.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A :class:`RunpodNetworkVolume` record.

            :raises: :class:`SemanticError` when ``spec`` is ``None``.
        """
        if spec is None:
            raise SemanticError("NetworkVolumesGroup.create requires a spec.")

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)

        existing = self._find_by_name(name=spec.name,
                                      data_center_id=spec.data_center_id,
                                      aspects=aspects)
        if existing is not None:
            rtnval = existing
            return rtnval

        leaf = compose_leaf(base=self.BASE_LEAF, parts=["network-volumes"])
        response = client.request(method="POST", leaf=leaf,
                                  json_body=spec.to_payload(),
                                  aspects=aspects)
        require_status(response=response, expected=(201,),
                       action="create network volume")

        payload = parse_object(response=response, action="create network volume")
        rtnval = RunpodNetworkVolume.from_dict(payload)
        return rtnval

    def list(self, *,
             aspects: Optional[AspectsRunpod] = None) -> List[RunpodNetworkVolume]:
        """
            List every network volume, following cursor pages transparently.

            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A list of :class:`RunpodNetworkVolume` records.
        """
        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["network-volumes"])

        def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
            params: Dict[str, str] = {"limit": str(aspects.page_size)}
            if cursor is not None:
                params["cursor"] = cursor
            response = client.request(method="GET", leaf=leaf,
                                      params=params, aspects=aspects)
            require_status(response=response, expected=(200,),
                           action="list network volumes")
            page = parse_object(response=response, action="list network volumes")
            return page

        rtnval: List[RunpodNetworkVolume] = []
        for entry in iter_cursor_pages(fetch_page=fetch_page,
                                       items_field="networkVolumes",
                                       action="list network volumes"):
            rtnval.append(RunpodNetworkVolume.from_dict(entry))

        return rtnval

    def delete(self, *, volume_id: str,
               aspects: Optional[AspectsRunpod] = None) -> None:
        """
            Delete a network volume. Deleting an unknown id is a no-op.

            :param volume_id: The network-volume identifier to delete.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``volume_id`` is empty
                or a dot segment.
        """
        require_identifier(name="volume_id", value=volume_id)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["network-volumes", volume_id])
        response = client.request(method="DELETE", leaf=leaf, aspects=aspects)

        if response.status_code == 404:
            return

        require_status(response=response, expected=(204,),
                       action="delete network volume")
        return

    def _find_by_name(self, *, name: str, data_center_id: str,
                       aspects: AspectsRunpod) -> Optional[RunpodNetworkVolume]:
        """
            Find an existing network volume by name and data center.

            :param name: The volume name to match.
            :param data_center_id: The data center to match.
            :param aspects: Behaviour control for the call.

            :returns: The matching :class:`RunpodNetworkVolume`, or ``None``.
        """
        volumes = self.list(aspects=aspects)
        for volume in volumes:
            if volume.name == name:
                if volume.data_center_id == data_center_id:
                    rtnval: Optional[RunpodNetworkVolume] = volume
                    return rtnval

        rtnval = None
        return rtnval


__all__ = ["NetworkVolumesGroup"]
