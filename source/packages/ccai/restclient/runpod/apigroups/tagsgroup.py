"""
    .. module:: tagsgroup
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`TagsGroup` api group
                   exposing RunPod REST v2 resource tagging.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


import os

from typing import Any, Dict, List, Optional

from ccai.errors.exceptions import SemanticError

from ccai.restclient.base.restapigroup import RestApiGroup

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.apigroups.groupsupport import (
    compose_leaf, iter_cursor_pages, parse_object, require_identifier,
    require_status, resolve_aspects
)


# Resource types ``apply`` accepts (the v1 collection names, kept for
# compatibility), mapped to the REST v2 ``ResourceType`` and the v2
# collection path the resource is read from. ``None`` marks a resource type
# REST v2 cannot tag.
_RESOURCE_TYPES: Dict[str, Optional[Dict[str, str]]] = {
    "pods": {"type": "POD", "collection": "pods"},
    "networkvolumes": {"type": "NETWORK_VOLUME",
                       "collection": "network-volumes"},
    "templates": None,
}

_SUPPORTED_RESOURCE_TYPES = tuple(_RESOURCE_TYPES.keys())


class TagsGroup(RestApiGroup):
    """
        :class:`TagsGroup` exposes RunPod resource tagging.

        REST v2 models a tag as its own ``{key, value}`` object
        (``/v2/tags``) that is attached to resources with
        ``PUT /v2/tags/{id}/resources/{resourceType}/{resourceId}`` and
        removed with the matching ``DELETE``.  :meth:`apply` keeps the v1
        call shape (a ``{key: value}`` map per resource) and translates it.
    """

    BASE_LEAF = "/v2"

    def apply(self, *, resource_type: str, resource_id: str,
              tags: Dict[str, str],
              aspects: Optional[AspectsRunpod] = None) -> None:
        """
            Apply a tag set to a resource.

            Every key in ``tags`` ends up attached with exactly the given
            value: a tag already attached with that key and another value is
            detached, an existing ``{key, value}`` tag is attached, and a
            missing one is created already attached to the resource.  Tags
            whose keys are not in ``tags`` are left alone (PATCH semantics).

            :param resource_type: One of ``pods`` / ``networkvolumes``
                (``templates`` cannot be tagged in REST v2).
            :param resource_id: The resource identifier.
            :param tags: The tag set to apply.
            :param aspects: Behaviour control for the call; ``None`` uses the
                client's constructor aspects.

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``resource_type`` is not a
                supported value or ``resource_id`` is empty or a dot segment;
                :class:`NotImplementedError` for ``templates``.
        """
        if resource_type not in _SUPPORTED_RESOURCE_TYPES:
            err_msg = ("'resource_type' must be one of {}.".format(
                ", ".join(_SUPPORTED_RESOURCE_TYPES)))
            raise SemanticError(err_msg)
        require_identifier(name="resource_id", value=resource_id)
        if tags is None:
            raise SemanticError("'tags' must be a dictionary.")

        mapping = _RESOURCE_TYPES[resource_type]
        if mapping is None:
            err_msg_lines = ["RunPod REST v2 cannot tag pod templates."]
            err_msg_lines.append("REASON: v2 tags attach only to the resource "
                                 "types POD, CLUSTER, SERVERLESS_ENDPOINT and "
                                 "NETWORK_VOLUME (ResourceType in the v2 "
                                 "OpenAPI document).")
            err_msg = os.linesep.join(err_msg_lines)
            raise NotImplementedError(err_msg)

        client = self.client
        aspects = resolve_aspects(client=client, aspects=aspects)

        v2_type = mapping["type"]
        attached = self._attached_tags(collection=mapping["collection"],
                                       resource_id=resource_id,
                                       aspects=aspects)

        known_tags: Optional[List[Dict[str, Any]]] = None

        for key, value in tags.items():
            already_attached = False
            for tag in attached:
                if tag.get("key") != key:
                    continue
                if tag.get("value") == value:
                    already_attached = True
                else:
                    self._detach(tag_id=tag["id"], v2_type=v2_type,
                                 resource_id=resource_id, aspects=aspects)

            if already_attached is True:
                continue

            if known_tags is None:
                known_tags = self._list_tags(aspects=aspects)

            tag_id: Optional[str] = None
            for tag in known_tags:
                if tag.get("key") == key and tag.get("value") == value:
                    tag_id = tag["id"]
                    break

            if tag_id is None:
                self._create_attached(key=key, value=value, v2_type=v2_type,
                                      resource_id=resource_id,
                                      aspects=aspects)
            else:
                self._attach(tag_id=tag_id, v2_type=v2_type,
                             resource_id=resource_id, aspects=aspects)

        return

    def _attached_tags(self, *, collection: str, resource_id: str,
                       aspects: AspectsRunpod) -> List[Dict[str, Any]]:
        """
            Read the tags currently attached to a resource (the ``tags``
            array of the v2 ``Pod`` / ``NetworkVolume`` record).

            :param collection: The v2 collection path segment.
            :param resource_id: The resource identifier.
            :param aspects: Behaviour control for the call.

            :returns: The attached tag references (``{id, key, value}``);
                empty when the resource reports none.
        """
        client = self.client
        leaf = compose_leaf(base=self.BASE_LEAF,
                            parts=[collection, resource_id])
        response = client.request(method="GET", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(200,),
                       action="read resource tags")
        payload = parse_object(response=response, action="read resource tags")

        rtnval: List[Dict[str, Any]] = []
        raw_tags = payload.get("tags")
        if isinstance(raw_tags, list):
            for tag in raw_tags:
                if isinstance(tag, dict):
                    rtnval.append(tag)

        return rtnval

    def _list_tags(self, *, aspects: AspectsRunpod) -> List[Dict[str, Any]]:
        """
            List every tag of the account (``GET /v2/tags``, cursor-paged).

            :param aspects: Behaviour control for the call.

            :returns: The raw tag dictionaries.
        """
        client = self.client
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["tags"])

        def fetch_page(cursor: Optional[str]) -> Dict[str, Any]:
            params: Dict[str, str] = {"limit": str(aspects.page_size)}
            if cursor is not None:
                params["cursor"] = cursor
            response = client.request(method="GET", leaf=leaf,
                                      params=params, aspects=aspects)
            require_status(response=response, expected=(200,),
                           action="list tags")
            page = parse_object(response=response, action="list tags")
            return page

        rtnval: List[Dict[str, Any]] = []
        for entry in iter_cursor_pages(fetch_page=fetch_page,
                                       items_field="tags",
                                       action="list tags"):
            rtnval.append(entry)

        return rtnval

    def _create_attached(self, *, key: str, value: str, v2_type: str,
                         resource_id: str, aspects: AspectsRunpod) -> None:
        """
            Create a tag already attached to the resource
            (``POST /v2/tags`` with ``resources``).

            :param key: The tag key.
            :param value: The tag value.
            :param v2_type: The REST v2 ``ResourceType``.
            :param resource_id: The resource identifier.
            :param aspects: Behaviour control for the call.

            :returns: ``None``.
        """
        client = self.client
        leaf = compose_leaf(base=self.BASE_LEAF, parts=["tags"])
        body: Dict[str, Any] = {
            "key": key,
            "value": value,
            "resources": [{"id": resource_id, "type": v2_type}],
        }
        response = client.request(method="POST", leaf=leaf, json_body=body,
                                  aspects=aspects)
        require_status(response=response, expected=(201,),
                       action="create tag")
        return

    def _attach(self, *, tag_id: str, v2_type: str, resource_id: str,
                aspects: AspectsRunpod) -> None:
        """
            Attach an existing tag to the resource.

            :param tag_id: The tag identifier.
            :param v2_type: The REST v2 ``ResourceType``.
            :param resource_id: The resource identifier.
            :param aspects: Behaviour control for the call.

            :returns: ``None``.
        """
        client = self.client
        leaf = compose_leaf(base=self.BASE_LEAF,
                            parts=["tags", tag_id, "resources", v2_type,
                                   resource_id])
        response = client.request(method="PUT", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(204,),
                       action="attach tag")
        return

    def _detach(self, *, tag_id: str, v2_type: str, resource_id: str,
                aspects: AspectsRunpod) -> None:
        """
            Detach a tag from the resource.

            :param tag_id: The tag identifier.
            :param v2_type: The REST v2 ``ResourceType``.
            :param resource_id: The resource identifier.
            :param aspects: Behaviour control for the call.

            :returns: ``None``.
        """
        client = self.client
        leaf = compose_leaf(base=self.BASE_LEAF,
                            parts=["tags", tag_id, "resources", v2_type,
                                   resource_id])
        response = client.request(method="DELETE", leaf=leaf, aspects=aspects)
        require_status(response=response, expected=(204,),
                       action="detach tag")
        return


__all__ = ["TagsGroup"]
