"""
    .. module:: gputypesgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`GpuTypesGroup` api group
                   exposing the RunPod GPU-type catalog endpoint.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import List, Optional

from ccai.restclient.base.restapigroup import RestApiGroup

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.apigroups.groupsupport import (
    compose_leaf, extract_items, parse_object, require_status,
    resolve_aspects
)
from ccai.restclient.runpod.model.runpodgputype import RunpodGpuType


class GpuTypesGroup(RestApiGroup):
    """
        :class:`GpuTypesGroup` exposes the RunPod GPU-type catalog endpoint.
        The REST v2 catalog
        (``GET /v2/catalog/gpus``) is a small, non-paged collection wrapped as
        ``{"gpus": [...]}``.
    """

    BASE_LEAF = "/v2"

    def list(self, *,
             aspects: Optional[AspectsRunpod] = None) -> List[RunpodGpuType]:
        """
            List every GPU type RunPod offers.

            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A list of :class:`RunpodGpuType` records.
        """
        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["catalog", "gpus"])
        response = client.request(method="GET", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(200,),
                       action="list gpu types")

        payload = parse_object(response=response, action="list gpu types")
        raw_entries = extract_items(payload=payload, items_field="gpus",
                                    action="list gpu types")

        rtnval: List[RunpodGpuType] = []
        for entry in raw_entries:
            rtnval.append(RunpodGpuType.from_dict(entry))

        return rtnval


__all__ = ["GpuTypesGroup"]
