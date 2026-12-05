"""
    .. module:: contractsupport
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Contract-test support for the RunPod REST v2 client: loads
                   the saved v2 OpenAPI document, matches recorded requests to
                   its operations, checks request bodies and query parameters
                   against its schemas, and answers with its examples through
                   a fake ``requests`` session (no network).

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


import json
import os

from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

from requests import Response


SPEC_RELATIVE_PATH = os.path.join("specs", "runpod-client",
                                  "runpod-rest-v2.openapi.json")

HTTP_METHODS = ("get", "post", "put", "patch", "delete")

_SPEC_CACHE: Dict[str, Any] = {}


def find_spec_path() -> str:
    """
        Locate the saved RunPod REST v2 OpenAPI document by walking up from
        this file to the repository root.

        :returns: The absolute path of the OpenAPI document.

        :raises: :class:`FileNotFoundError` when the document is not found.
    """
    current = os.path.dirname(os.path.abspath(__file__))
    while True:
        candidate = os.path.join(current, SPEC_RELATIVE_PATH)
        if os.path.isfile(candidate):
            rtnval = candidate
            return rtnval
        parent = os.path.dirname(current)
        if parent == current:
            raise FileNotFoundError(SPEC_RELATIVE_PATH)
        current = parent


def load_spec() -> Dict[str, Any]:
    """
        Load (once) the saved RunPod REST v2 OpenAPI document.

        :returns: The decoded OpenAPI document.
    """
    if "spec" not in _SPEC_CACHE:
        with open(find_spec_path(), "r", encoding="utf-8") as spec_file:
            _SPEC_CACHE["spec"] = json.load(spec_file)

    rtnval = _SPEC_CACHE["spec"]
    return rtnval


def resolve_ref(spec: Dict[str, Any], node: Dict[str, Any]) -> Dict[str, Any]:
    """
        Follow ``$ref`` links inside the OpenAPI document.

        :param spec: The OpenAPI document.
        :param node: A schema, parameter or response object.

        :returns: The referenced object (or ``node`` itself).
    """
    while isinstance(node, dict) and "$ref" in node:
        target: Any = spec
        for part in node["$ref"].lstrip("#/").split("/"):
            target = target[part]
        node = target

    rtnval = node
    return rtnval


def match_operation(spec: Dict[str, Any], method: str,
                    path: str) -> Tuple[str, Dict[str, Any]]:
    """
        Find the spec operation a request was sent to.

        :param spec: The OpenAPI document.
        :param method: The HTTP method.
        :param path: The request path (percent-encoded).

        :returns: The matching ``(path_template, operation)``.

        :raises: :class:`AssertionError` when no operation matches.
    """
    sent_parts = path.split("/")
    for template, path_item in spec["paths"].items():
        template_parts = template.split("/")
        if len(template_parts) != len(sent_parts):
            continue

        matched = True
        for template_part, sent_part in zip(template_parts, sent_parts):
            if template_part.startswith("{") and template_part.endswith("}"):
                if len(sent_part) == 0:
                    matched = False
                    break
            elif template_part != sent_part:
                matched = False
                break

        if matched is True and method.lower() in path_item:
            rtnval = (template, path_item[method.lower()])
            return rtnval

    raise AssertionError("No REST v2 operation for {} {}".format(method, path))


def operation_parameters(spec: Dict[str, Any], template: str,
                         operation: Dict[str, Any],
                         location: str) -> Dict[str, Dict[str, Any]]:
    """
        Collect the declared parameters of one location for an operation.

        :param spec: The OpenAPI document.
        :param template: The operation's path template.
        :param operation: The operation object.
        :param location: ``query`` / ``path`` / ``header``.

        :returns: Parameter name -> parameter object.
    """
    declared: Dict[str, Dict[str, Any]] = {}
    raw_parameters = list(spec["paths"][template].get("parameters", []))
    raw_parameters.extend(operation.get("parameters", []))
    for raw in raw_parameters:
        parameter = resolve_ref(spec, raw)
        if parameter.get("in") == location:
            declared[parameter["name"]] = parameter

    rtnval = declared
    return rtnval


def success_statuses(operation: Dict[str, Any]) -> List[int]:
    """
        List the 2xx statuses an operation declares.

        :param operation: The operation object.

        :returns: The declared 2xx status codes.
    """
    rtnval: List[int] = []
    for code in operation.get("responses", {}).keys():
        if code.isdigit() and code.startswith("2"):
            rtnval.append(int(code))
    return rtnval


def response_example(spec: Dict[str, Any], operation: Dict[str, Any],
                     status: int) -> Optional[Any]:
    """
        Read the first JSON example of a declared response.

        :param spec: The OpenAPI document.
        :param operation: The operation object.
        :param status: The response status.

        :returns: The example value, or ``None`` when the response has no
            JSON body.
    """
    response = resolve_ref(spec, operation["responses"][str(status)])
    content = response.get("content", {}).get("application/json")
    if content is None:
        return None

    examples = content.get("examples")
    if examples:
        first = list(examples.values())[0]
        first = resolve_ref(spec, first)
        rtnval = first.get("value")
        return rtnval

    rtnval = content.get("example")
    return rtnval


def request_body_schema(spec: Dict[str, Any],
                        operation: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
        Read the JSON request-body schema of an operation.

        :param spec: The OpenAPI document.
        :param operation: The operation object.

        :returns: The schema, or ``None`` when the operation takes no body.
    """
    body = operation.get("requestBody")
    if body is None:
        return None

    body = resolve_ref(spec, body)
    content = body.get("content", {}).get("application/json")
    if content is None:
        return None

    rtnval = content.get("schema")
    return rtnval


_JSON_TYPES = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "boolean": (bool,),
    "null": (type(None),),
}


def _type_matches(expected: str, instance: Any) -> bool:
    """
        Check one JSON-schema ``type`` keyword value.

        :param expected: The JSON type name.
        :param instance: The value to check.

        :returns: ``True`` when ``instance`` has the JSON type.
    """
    if expected == "integer":
        rtnval = isinstance(instance, int) and not isinstance(instance, bool)
        return rtnval
    if expected == "number":
        rtnval = isinstance(instance, (int, float)) and not isinstance(instance, bool)
        return rtnval

    rtnval = isinstance(instance, _JSON_TYPES.get(expected, (object,)))
    return rtnval


def _evaluated_properties(spec: Dict[str, Any], schema: Dict[str, Any]) -> List[str]:
    """
        Collect the property names a schema (with its ``allOf`` parts)
        evaluates, for ``unevaluatedProperties`` checks.

        :param spec: The OpenAPI document.
        :param schema: The schema.

        :returns: The evaluated property names.
    """
    schema = resolve_ref(spec, schema)
    names: List[str] = list(schema.get("properties", {}).keys())
    for part in schema.get("allOf", []):
        names.extend(_evaluated_properties(spec, part))
    rtnval = names
    return rtnval


def validate(spec: Dict[str, Any], schema: Dict[str, Any], instance: Any,
             where: str = "$") -> List[str]:
    """
        Validate a value against a schema of the OpenAPI document.

        Supports the keywords the RunPod v2 request schemas use: ``$ref``,
        ``allOf``, ``anyOf``, ``oneOf``, ``type``, ``enum``, ``const``,
        ``required``, ``properties``, ``additionalProperties``,
        ``unevaluatedProperties``, ``items``, ``minimum``, ``maximum``,
        ``minLength`` and ``maxLength``.

        :param spec: The OpenAPI document.
        :param schema: The schema to validate against.
        :param instance: The value to validate.
        :param where: The JSON path of ``instance`` (for messages).

        :returns: A list of validation errors (empty when valid).
    """
    schema = resolve_ref(spec, schema)
    errors: List[str] = []

    for part in schema.get("allOf", []):
        errors.extend(validate(spec, part, instance, where))

    for keyword in ("anyOf", "oneOf"):
        if keyword in schema:
            passing = [part for part in schema[keyword]
                       if len(validate(spec, part, instance, where)) == 0]
            if len(passing) == 0:
                errors.append("{}: matches no {} branch".format(where, keyword))

    expected_type = schema.get("type")
    if expected_type is not None:
        expected_types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_type_matches(name, instance) for name in expected_types):
            errors.append("{}: expected {}, got {!r}".format(where, expected_types, instance))
            return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append("{}: {!r} not in {}".format(where, instance, schema["enum"]))
    if "const" in schema and instance != schema["const"]:
        errors.append("{}: {!r} != const {!r}".format(where, instance, schema["const"]))

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append("{}: {} < minimum {}".format(where, instance, schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append("{}: {} > maximum {}".format(where, instance, schema["maximum"]))

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append("{}: shorter than {}".format(where, schema["minLength"]))
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append("{}: longer than {}".format(where, schema["maxLength"]))

    if isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            errors.extend(validate(spec, schema["items"], item,
                                   "{}[{}]".format(where, index)))

    if isinstance(instance, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in instance:
                errors.append("{}: missing required {!r}".format(where, name))
        for name, value in instance.items():
            if name in properties:
                errors.extend(validate(spec, properties[name], value,
                                       "{}.{}".format(where, name)))

        additional = schema.get("additionalProperties")
        if additional is False:
            for name in instance:
                if name not in properties:
                    errors.append("{}: additional property {!r} not allowed".format(where, name))
        elif isinstance(additional, dict):
            for name, value in instance.items():
                if name not in properties:
                    errors.extend(validate(spec, additional, value,
                                           "{}.{}".format(where, name)))

        if schema.get("unevaluatedProperties") is False:
            evaluated = _evaluated_properties(spec, schema)
            for name in instance:
                if name not in evaluated:
                    errors.append("{}: unevaluated property {!r} not allowed".format(where, name))

    return errors


def make_response(*, status: int, body: Any = None, url: str = "",
                  content_type: str = "application/json") -> Response:
    """
        Build a :class:`Response` carrying a JSON body.

        :param status: The HTTP status.
        :param body: The JSON body, or ``None`` for an empty body.
        :param url: The request URL.
        :param content_type: The response content type.

        :returns: A populated :class:`Response`.
    """
    response = Response()
    response.status_code = status
    response.url = url
    response.encoding = "utf-8"
    if body is None:
        response._content = b""
    else:
        response._content = json.dumps(body).encode("utf-8")
        response.headers["Content-Type"] = content_type
    rtnval = response
    return rtnval


class SpecCall:
    """
        One request recorded by :class:`SpecDrivenSession`.
    """

    def __init__(self, *, method: str, path: str, template: str,
                 operation_id: str, params: Dict[str, str],
                 body: Any, status: int) -> None:
        """
            Initialize a :class:`SpecCall`.

            :param method: The HTTP method.
            :param path: The request path (percent-encoded).
            :param template: The matched spec path template.
            :param operation_id: The matched spec ``operationId``.
            :param params: The query parameters sent.
            :param body: The decoded JSON body sent, or ``None``.
            :param status: The status answered.

            :returns: ``None``.
        """
        self.method = method
        self.path = path
        self.template = template
        self.operation_id = operation_id
        self.params = params
        self.body = body
        self.status = status
        return


class SpecDrivenSession:
    """
        A fake ``requests`` session that answers every request from the
        saved RunPod REST v2 OpenAPI document.

        Each request is matched to its spec operation; its query parameter
        names and values and its JSON body are checked against the
        operation's declarations (violations are collected in
        :attr:`violations`), and it is answered with the operation's
        declared success status and example body.  Per-operation overrides
        (``status``, ``body``) can be queued with :meth:`answer`.
    """

    def __init__(self) -> None:
        """
            Initialize a :class:`SpecDrivenSession`.

            :returns: ``None``.
        """
        self.spec = load_spec()
        self.calls: List[SpecCall] = []
        self.violations: List[str] = []
        self.headers: Dict[str, str] = {}
        self._answers: Dict[str, List[Tuple[int, Any]]] = {}
        return

    def answer(self, *, operation_id: str, status: int, body: Any = None) -> None:
        """
            Queue an answer for the next call of an operation.

            :param operation_id: The spec ``operationId``.
            :param status: The status to answer with.
            :param body: The JSON body to answer with (``None`` for none).

            :returns: ``None``.
        """
        self._answers.setdefault(operation_id, []).append((status, body))
        return

    def operation_ids(self) -> List[str]:
        """
            List the operations called so far, in order.

            :returns: The ``operationId`` of every recorded call.
        """
        rtnval = [call.operation_id for call in self.calls]
        return rtnval

    def request(self, method: str, url: str, params: Optional[Dict[str, str]] = None,
                data: Optional[bytes] = None, headers: Optional[Dict[str, str]] = None,
                timeout: Any = None, verify: Any = None, **kwargs: Any) -> Response:
        """
            Answer a request from the OpenAPI document.

            :param method: The HTTP method.
            :param url: The request URL.
            :param params: The query parameters.
            :param data: The raw request body.
            :param headers: The request headers.
            :param timeout: Ignored.
            :param verify: Ignored.

            :returns: The answering :class:`Response`.
        """
        path = urlsplit(url).path
        template, operation = match_operation(self.spec, method, path)
        operation_id = operation.get("operationId", "")
        where = "{} {}".format(method, template)

        sent_params: Dict[str, str] = dict(params or {})
        declared_query = operation_parameters(self.spec, template, operation, "query")
        for name, value in sent_params.items():
            if name not in declared_query:
                self.violations.append("{}: undeclared query parameter {!r}".format(where, name))
                continue
            schema = resolve_ref(self.spec, declared_query[name].get("schema", {}))
            if schema.get("type") == "integer":
                try:
                    typed_value: Any = int(value)
                except ValueError:
                    self.violations.append("{}: query {!r}={!r} is not an integer".format(
                        where, name, value))
                    continue
            else:
                typed_value = value
            for error in validate(self.spec, schema, typed_value, "query." + name):
                self.violations.append("{}: {}".format(where, error))

        for segment in path.split("/"):
            if unquote(segment) in (".", ".."):
                self.violations.append("{}: dot segment in path".format(where))

        body: Any = None
        body_schema = request_body_schema(self.spec, operation)
        if data is not None:
            body = json.loads(data.decode("utf-8"))
            if body_schema is None:
                self.violations.append("{}: body sent to an operation without one".format(where))
            else:
                for error in validate(self.spec, body_schema, body, "body"):
                    self.violations.append("{}: {}".format(where, error))
        elif body_schema is not None and operation.get("requestBody", {}).get("required") is True:
            self.violations.append("{}: required request body missing".format(where))

        queued = self._answers.get(operation_id)
        if queued:
            status, answer_body = queued.pop(0)
        else:
            status = success_statuses(operation)[0]
            answer_body = response_example(self.spec, operation, status)

        self.calls.append(SpecCall(method=method.upper(), path=path, template=template,
                                   operation_id=operation_id, params=sent_params,
                                   body=body, status=status))

        content_type = "application/json"
        if status >= 400:
            content_type = "application/problem+json"
        rtnval = make_response(status=status, body=answer_body, url=url,
                               content_type=content_type)
        return rtnval


__all__ = ["find_spec_path", "load_spec", "resolve_ref", "match_operation",
           "operation_parameters", "success_statuses", "response_example",
           "request_body_schema", "validate", "make_response", "SpecCall",
           "SpecDrivenSession"]
