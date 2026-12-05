"""
    .. module:: datacentersgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`DataCentersGroup` api
                   group exposing the RunPod data-center catalog endpoint.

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
from ccai.restclient.runpod.model.runpoddatacenter import RunpodDataCenter


class DataCentersGroup(RestApiGroup):
    """
        :class:`DataCentersGroup` exposes the RunPod data-center catalog
        endpoint. The REST v2 catalog
        (``GET /v2/catalog/datacenters``) is a small, non-paged collection wrapped as
        ``{"dataCenters": [...]}``.
    """

    BASE_LEAF = "/v2"

    def list(self, *,
             aspects: Optional[AspectsRunpod] = None) -> List[RunpodDataCenter]:
        """
            List every RunPod data center.

            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A list of :class:`RunpodDataCenter` records.
        """
        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["catalog", "datacenters"])
        response = client.request(method="GET", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(200,),
                       action="list data centers")

        payload = parse_object(response=response, action="list data centers")
        raw_entries = extract_items(payload=payload, items_field="dataCenters",
                                    action="list data centers")

        rtnval: List[RunpodDataCenter] = []
        for entry in raw_entries:
            rtnval.append(RunpodDataCenter.from_dict(entry))

        return rtnval


__all__ = ["DataCentersGroup"]
