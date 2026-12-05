"""
    .. module:: groupsupport
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains shared helpers used by the RunPod
                   api-group classes — URL composition and HTTP-error
                   reclassification.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


import os

from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple
from urllib.parse import quote

from requests import Response

from ccai.errors.exceptions import SemanticError

from ccai.restclient.runpod.aspectsrunpod import AspectsRunpod
from ccai.restclient.runpod.exceptions.runpoderrors import (
    RunpodAuthenticationError, RunpodError
)


def resolve_aspects(*, client: Any, aspects: Optional[AspectsRunpod]) -> AspectsRunpod:
    """
        Resolve the aspects for a call: an explicit ``aspects`` argument wins,
        otherwise the default aspects the client was constructed with apply.

        :param client: The owning :class:`RunpodClient`.
        :param aspects: The aspects passed to the call, or ``None``.

        :returns: The :class:`AspectsRunpod` to use for the call.
    """
    if aspects is None:
        rtnval = client.aspects
        return rtnval

    rtnval = aspects
    return rtnval


def require_identifier(*, name: str, value: str) -> None:
    """
        Validate a resource identifier that is sent as one URL path segment.

        :param name: The argument name, used in the error message.
        :param value: The identifier to check.

        :returns: ``None``.

        :raises: :class:`SemanticError` when ``value`` is ``None``, empty, or a
            dot segment (``.`` / ``..``) that would move the request to
            another route.
    """
    if value is None or len(value) == 0:
        raise SemanticError("'{}' must be a non-empty string.".format(name))

    if value in (".", ".."):
        err_msg_lines = ["'{}' must not be a dot segment.".format(name)]
        err_msg_lines.append("FOUND: {!r}".format(value))
        err_msg = os.linesep.join(err_msg_lines)
        raise SemanticError(err_msg)

    return


def encode_segment(*, segment: str) -> str:
    """
        Percent-encode a single URL path segment.

        :param segment: The path segment to encode. Must be a non-empty
            string.

        :returns: The percent-encoded segment.

        :raises: :class:`SemanticError` when ``segment`` is ``None`` or
            empty.
    """
    if segment is None:
        raise SemanticError("A RunPod URL path segment must not be None.")
    if not isinstance(segment, str):
        raise SemanticError("A RunPod URL path segment must be a string.")
    if len(segment) == 0:
        raise SemanticError("A RunPod URL path segment must not be empty.")

    rtnval = quote(segment, safe="")
    return rtnval


def compose_leaf(*, base: str, parts: List[str]) -> str:
    """
        Compose a REST leaf path by joining ``base`` with per-segment
        percent-encoded ``parts``.

        :param base: The base leaf path (e.g. ``"/v2"``).
        :param parts: The path segments to append. Each segment is
            percent-encoded; empty / ``None`` segments are rejected.

        :returns: The composed leaf path.

        :raises: :class:`SemanticError` when ``parts`` is ``None`` or holds
            an empty / ``None`` segment.
    """
    if parts is None:
        raise SemanticError("compose_leaf requires a non-None parts list.")

    encoded_parts: List[str] = []
    for part in parts:
        encoded_parts.append(encode_segment(segment=part))

    trimmed_base = base
    if trimmed_base.endswith("/"):
        trimmed_base = trimmed_base[:-1]

    joined = "/".join(encoded_parts)
    rtnval = "{}/{}".format(trimmed_base, joined)
    return rtnval


def raise_for_status(*, response: Response, action: str) -> None:
    """
        Reclassify a non-2xx RunPod response into a typed exception.

        :param response: The :class:`Response` to inspect.
        :param action: A short description of the attempted action.

        :returns: ``None``.

        :raises: :class:`RunpodAuthenticationError` on HTTP 401 / 403;
            :class:`RunpodError` on every other non-2xx status.
    """
    status = response.status_code
    if 200 <= status < 300:
        return

    err_msg_lines = ["RunPod API call failed: {}.".format(action)]
    err_msg_lines.append("STATUS: {}".format(status))
    err_msg_lines.append("RESPONSE:")
    err_msg_lines.append(response.text)
    err_msg = os.linesep.join(err_msg_lines)

    if status == 401 or status == 403:
        raise RunpodAuthenticationError(err_msg)

    raise RunpodError(err_msg)


def safe_json(*, response: Response) -> Dict[str, Any]:
    """
        Parse a response body as a JSON object, degrading to an empty dict.

        Retained for compatibility; the api groups use :func:`parse_object`,
        which raises instead of masking an unexpected body.

        :param response: The :class:`Response` to parse.

        :returns: The decoded object, or an empty dict.
    """
    try:
        payload = response.json()
    except ValueError:
        rtnval: Dict[str, Any] = {}
        return rtnval

    if not isinstance(payload, dict):
        rtnval = {}
        return rtnval

    rtnval = payload
    return rtnval


def require_status(*, response: Response, expected: Tuple[int, ...],
                   action: str) -> None:
    """
        Check a RunPod response against the success statuses the REST v2
        specification declares for the operation.

        :param response: The :class:`Response` to inspect.
        :param expected: The success statuses the operation declares.
        :param action: A short description of the attempted action.

        :returns: ``None``.

        :raises: :class:`RunpodAuthenticationError` on HTTP 401 / 403;
            :class:`RunpodError` on any other status outside ``expected``,
            including an undeclared 2xx status.
    """
    raise_for_status(response=response, action=action)

    status = response.status_code
    if status not in expected:
        err_msg_lines = ["RunPod API call returned an unexpected status: "
                         "{}.".format(action)]
        err_msg_lines.append("EXPECTED: {}".format(
            ", ".join([str(code) for code in expected])))
        err_msg_lines.append("STATUS: {}".format(status))
        err_msg_lines.append("RESPONSE:")
        err_msg_lines.append(response.text)
        err_msg = os.linesep.join(err_msg_lines)
        raise RunpodError(err_msg)

    return


def parse_object(*, response: Response, action: str) -> Dict[str, Any]:
    """
        Parse a successful response body that must be a JSON object.

        :param response: The :class:`Response` to parse.
        :param action: A short description of the attempted action.

        :returns: The decoded JSON object.

        :raises: :class:`RunpodError` when the body is not valid JSON or is
            not a JSON object.
    """
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if not isinstance(payload, dict):
        err_msg_lines = ["RunPod API response is not a JSON object: "
                         "{}.".format(action)]
        err_msg_lines.append("STATUS: {}".format(response.status_code))
        err_msg_lines.append("RESPONSE:")
        err_msg_lines.append(response.text)
        err_msg = os.linesep.join(err_msg_lines)
        raise RunpodError(err_msg)

    rtnval = payload
    return rtnval


def extract_items(*, payload: Dict[str, Any], items_field: str,
                  action: str) -> List[Dict[str, Any]]:
    """
        Read the resource-named item array of a REST v2 list response (for
        example ``{"pods": [...]}``).

        :param payload: The decoded response object.
        :param items_field: The resource-named key holding the item array.
        :param action: A short description of the attempted action.

        :returns: The list of raw item dictionaries.

        :raises: :class:`RunpodError` when the key is missing or does not
            hold an array of objects.
    """
    items = payload.get(items_field)

    valid = isinstance(items, list)
    if valid is True:
        for item in items:
            if not isinstance(item, dict):
                valid = False
                break

    if valid is False:
        err_msg_lines = ["RunPod list response does not carry the expected "
                         "item array: {}.".format(action)]
        err_msg_lines.append("EXPECTED FIELD: {}".format(items_field))
        err_msg_lines.append("FOUND KEYS: {}".format(
            ", ".join(sorted(payload.keys()))))
        err_msg = os.linesep.join(err_msg_lines)
        raise RunpodError(err_msg)

    rtnval: List[Dict[str, Any]] = list(items)
    return rtnval


def iter_cursor_pages(*, fetch_page: Callable[[Optional[str]], Dict[str, Any]],
                       items_field: str,
                       action: str = "list") -> Iterator[Dict[str, Any]]:
    """
        Iterate a cursor-paginated RunPod REST v2 list endpoint, yielding each
        raw item dictionary across every page.

        Every v2 list page carries the items under a resource-named key and a
        ``pagination`` object ``{"nextCursor": str|null, "hasNextPage": bool}``;
        traversal follows ``nextCursor`` while ``hasNextPage`` is ``true``.

        :param fetch_page: Callable accepting the current cursor token
            (``None`` on the first call) and returning the decoded page
            object.
        :param items_field: The resource-named key holding the page items
            (``pods``, ``templates``, ``networkVolumes``, ``tags``).
        :param action: A short description used in error messages.

        :returns: An iterator over the raw item dictionaries.

        :raises: :class:`RunpodError` when a page lacks the item array or the
            ``pagination`` object, when ``hasNextPage`` is ``true`` without a
            ``nextCursor``, or when a cursor repeats (cursor cycle).
    """
    cursor: Optional[str] = None
    seen_cursors: List[str] = []
    while True:
        page = fetch_page(cursor)

        items = extract_items(payload=page, items_field=items_field,
                              action=action)
        for item in items:
            yield item

        pagination = page.get("pagination")
        if not isinstance(pagination, dict):
            err_msg_lines = ["RunPod list response carries no pagination "
                             "object: {}.".format(action)]
            err_msg_lines.append("FOUND KEYS: {}".format(
                ", ".join(sorted(page.keys()))))
            err_msg = os.linesep.join(err_msg_lines)
            raise RunpodError(err_msg)

        has_next_page = pagination.get("hasNextPage")
        if has_next_page is not True:
            break

        next_cursor = pagination.get("nextCursor")
        if not isinstance(next_cursor, str) or len(next_cursor) == 0:
            err_msg_lines = ["RunPod list response reports another page but "
                             "no cursor: {}.".format(action)]
            err_msg_lines.append("PAGINATION: {!r}".format(pagination))
            err_msg = os.linesep.join(err_msg_lines)
            raise RunpodError(err_msg)

        if next_cursor in seen_cursors:
            err_msg_lines = ["RunPod cursor pagination detected a cursor cycle."]
            err_msg_lines.append("REPEATED CURSOR: {}".format(next_cursor))
            err_msg = os.linesep.join(err_msg_lines)
            raise RunpodError(err_msg)

        seen_cursors.append(next_cursor)
        cursor = next_cursor
    return


__all__ = ["resolve_aspects", "require_identifier", "encode_segment",
           "compose_leaf", "raise_for_status", "require_status",
           "parse_object", "extract_items", "safe_json", "iter_cursor_pages"]
