"""
    .. module:: podtemplatesgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`PodTemplatesGroup` api
                   group exposing the RunPod pod-template endpoints.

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
from ccai.restclient.runpod.model.runpodpodtemplate import RunpodPodTemplate
from ccai.restclient.runpod.specs.runpodpodtemplatespec import (
    RunpodPodTemplateSpec
)


class PodTemplatesGroup(RestApiGroup):
    """
        :class:`PodTemplatesGroup` exposes the RunPod pod-template endpoints
        — cursor-paged list, idempotent create, and idempotent delete.
    """

    BASE_LEAF = "/v2"

    def list(self, *,
             aspects: Optional[AspectsRunpod] = None) -> List[RunpodPodTemplate]:
        """
            List every pod template, following cursor pages transparently.

            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A list of :class:`RunpodPodTemplate` records.
        """
        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["templates"])

        def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
            params: Dict[str, str] = {"limit": str(aspects.page_size)}
            if cursor is not None:
                params["cursor"] = cursor
            response = client.request(method="GET", leaf=leaf,
                                      params=params, aspects=aspects)
            require_status(response=response, expected=(200,),
                           action="list pod templates")
            page = parse_object(response=response, action="list pod templates")
            return page

        rtnval: List[RunpodPodTemplate] = []
        for entry in iter_cursor_pages(fetch_page=fetch_page,
                                       items_field="templates",
                                       action="list pod templates"):
            rtnval.append(RunpodPodTemplate.from_dict(entry))

        return rtnval

    def create(self, *, spec: RunpodPodTemplateSpec,
               aspects: Optional[AspectsRunpod] = None) -> RunpodPodTemplate:
        """
            Create a pod template. An existing template carrying the same
            name is returned unchanged (idempotent create).

            :param spec: The :class:`RunpodPodTemplateSpec` to realise.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: A :class:`RunpodPodTemplate` record.

            :raises: :class:`SemanticError` when ``spec`` is ``None``.
        """
        if spec is None:
            raise SemanticError("PodTemplatesGroup.create requires a spec.")

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)

        existing = self._find_by_name(name=spec.name, aspects=aspects)
        if existing is not None:
            rtnval = existing
            return rtnval

        leaf = compose_leaf(base=self.BASE_LEAF, parts=["templates"])
        response = client.request(method="POST", leaf=leaf,
                                  json_body=spec.to_payload(),
                                  aspects=aspects)
        require_status(response=response, expected=(201,),
                       action="create pod template")

        payload = parse_object(response=response, action="create pod template")
        rtnval = RunpodPodTemplate.from_dict(payload)
        return rtnval

    def delete(self, *, template_id: str,
               aspects: Optional[AspectsRunpod] = None) -> None:
        """
            Delete a pod template. Deleting an unknown id is a no-op.

            :param template_id: The template identifier to delete.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``template_id`` is empty
                or a dot segment.
        """
        require_identifier(name="template_id", value=template_id)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["templates", template_id])
        response = client.request(method="DELETE", leaf=leaf, aspects=aspects)

        if response.status_code == 404:
            return

        require_status(response=response, expected=(204,),
                       action="delete pod template")
        return

    def _find_by_name(self, *, name: str,
                       aspects: AspectsRunpod) -> Optional[RunpodPodTemplate]:
        """
            Find an existing pod template by name.

            :param name: The template name to match.
            :param aspects: Behaviour control for the call.

            :returns: The matching :class:`RunpodPodTemplate`, or ``None``.
        """
        templates = self.list(aspects=aspects)
        for template in templates:
            if template.name == name:
                rtnval: Optional[RunpodPodTemplate] = template
                return rtnval

        rtnval = None
        return rtnval


__all__ = ["PodTemplatesGroup"]
