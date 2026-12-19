"""Compares a response with contract/openapi.yaml and contract/errors.yaml (TC-CMN-902)."""
import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry
from referencing.jsonschema import DRAFT202012

SPEC = Path(__file__).resolve().parents[2]
OPENAPI = yaml.safe_load((SPEC / "contract/openapi.yaml").read_text(encoding="utf-8"))
ERRORS = yaml.safe_load((SPEC / "contract/errors.yaml").read_text(encoding="utf-8"))["errors"]
BASE = OPENAPI["servers"][0]["url"]
_REGISTRY = Registry().with_resource("urn:openapi", DRAFT202012.create_resource(OPENAPI))


def _at(pointer):
    """The node at a JSON pointer, with the pointer it was found at once a $ref is followed."""
    node = OPENAPI
    for key in pointer.split("/")[1:]:
        node = node[key.replace("~1", "/").replace("~0", "~")]
    return _at(node["$ref"][1:]) if "$ref" in node else (node, pointer)


def _escape(key):
    return key.replace("~", "~0").replace("/", "~1")


def operation(method, path):
    """The contract's path template for a request, or None."""
    for template, item in OPENAPI["paths"].items():
        pattern = re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(template))
        if method.lower() in item and re.fullmatch(pattern, path):
            return template
    return None


def mismatches(method, path, status, headers, body):
    """What is wrong with a response to a request on the API. `body` is called to read it as JSON."""
    found = []
    if "no-store" not in headers.get("cache-control", ""):
        found.append("SEC-021: no Cache-Control: no-store")
    if not re.fullmatch("[0-9a-f]{32}", headers.get("correlation-id", "")):
        found.append("DOC-ARCH §9.3: no valid Correlation-Id")

    template = operation(method, path.removeprefix(BASE))
    if template is None:
        # Not in the contract, so only the rule for every error applies (DOC-API §8).
        response, pointer = _at("/components/responses/Problem")
        if status < 400:
            found.append(f"answered {status}, but the contract has no such operation")
    else:
        responses = f"/paths/{_escape(template)}/{method.lower()}/responses"
        documented = _at(responses)[0]
        key = next((k for k in (str(status), "default") if k in documented), None)
        if key is None:
            return [*found, f"status {status} is not in the contract"]
        response, pointer = _at(f"{responses}/{key}")

    if "content" not in response:
        return found
    media = headers.get("content-type", "").split(";")[0].strip()
    if media not in response["content"]:
        return [*found, f"content type {media or 'missing'}, not {' or '.join(response['content'])}"]
    if not media.endswith("json"):
        return found

    value = body()
    schema = {"$ref": f"urn:openapi#{pointer}/content/{_escape(media)}/schema"}
    validator = Draft202012Validator(schema, registry=_REGISTRY, format_checker=FormatChecker())
    found += [f"{error.json_path}: {error.message}" for error in validator.iter_errors(value)]
    if media == "application/problem+json":
        found += _problem(status, value)
    return found


def _problem(status, problem):
    code = problem.get("code")
    if code not in ERRORS:
        return [f"{code} is not in contract/errors.yaml"]
    row = ERRORS[code]
    expected = {key: row[key] for key in ("status", "outcome", "retryable", "title")}
    expected["type"] = f"https://marites.example/errors/{code}"
    found = [f"{code}: {key} is {problem.get(key)!r}, not {value!r}" for key, value in expected.items() if problem.get(key) != value]
    return found if status == row["status"] else [*found, f"{code}: answered with status {status}, not {row['status']}"]
