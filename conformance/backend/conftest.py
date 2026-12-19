"""The harness of the backend suite (DOC-VERIFY §3). Started by conformance/run.py, which starts the compose setup first."""
import json
import os
import re
import time
from pathlib import Path

import contract
import httpx
import psycopg
import pytest

GATEWAY = "http://127.0.0.1:8080"
VARIANT = json.loads(Path(os.environ["MARITES_VARIANT_FILE"]).read_text(encoding="utf-8"))
OUT = Path(os.environ["MARITES_RESULTS"])

_results = {}
_mismatches = []
_statuses = []


def pytest_configure(config):
    config.addinivalue_line("markers", "case(id): the TC- ID the test belongs to (DR-014)")


def pytest_collection_modifyitems(items):
    for item in items:
        if item.get_closest_marker("case") is None:
            raise pytest.UsageError(f"{item.nodeid} names no case")
    # TC-CMN-902 judges the responses of every other case, so it runs last.
    items.sort(key=lambda item: item.get_closest_marker("case").args[0] == "TC-CMN-902")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    case = item.get_closest_marker("case").args[0]
    entry = _results.setdefault(case, {"result": "pass", "evidence": []})
    if report.failed:
        entry["result"] = "fail"
        entry["evidence"].append(f"{item.name}: {report.longreprtext}")
    elif report.skipped:
        entry["result"] = "not_run" if entry["result"] == "pass" else entry["result"]
    if report.when == "teardown":
        entry["evidence"] += [f"{item.name}: {line}" for line in item.funcargs.get("evidence", [])]
    return report


def pytest_sessionfinish():
    OUT.write_text(json.dumps(_results), encoding="utf-8")


@pytest.fixture
def evidence():
    """What the case saw. A list of lines, kept with the recorded run."""
    return []


@pytest.fixture
def api(api_on):
    """An HTTP client of the main backend whose every response on the API is checked against the contract."""
    return api_on(8080)


@pytest.fixture
def api_on(evidence):
    """An HTTP client on a gateway port (DR-029: 8081 and 8082 reach the extra backends), checked like `api`."""
    opened = []

    def check(response):
        response.read()
        request = response.request
        evidence.append(f"{request.method} {request.url} -> {response.status_code} {response.text[:2000]}")
        if not request.url.path.startswith((contract.BASE + "/", "/mcp")):
            return
        _statuses.append(response.status_code)
        found = contract.mismatches(request.method, request.url.path, response.status_code, response.headers, response.json)
        _mismatches.extend(f"{request.method} {request.url.path} -> {response.status_code}: {problem}" for problem in found)

    def client(port):
        opened.append(httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, event_hooks={"response": [check]}))
        return opened[-1]

    yield client
    for opened_client in opened:
        opened_client.close()


@pytest.fixture
def clock():
    """Moves every backend's clock forward (DOC-VERIFY §3, DR-017, DR-029). Never back."""
    path = Path(os.environ["MARITES_CLOCK_DIR"]) / "offset"

    def advance(seconds):
        path.write_text(str(int(path.read_text(encoding="utf-8")) + int(seconds)), encoding="utf-8")
        # shortcut: a fixed wait for the bind mount to show the file to the backends; poll something if it ever flakes.
        time.sleep(1)

    return advance


def parameter(id):
    """The default of a PRM- parameter, from DOC-REQ §1 (DOC-VERIFY §5)."""
    text = (contract.SPEC / "03-requirements.md").read_text(encoding="utf-8")
    return int(re.search(rf"^\| {re.escape(id)} \| [^|]+\| (\d+) \|", text, re.M)[1])


@pytest.fixture
def contract_run():
    """Every API response of this run: the statuses seen and what did not match the contract."""
    return _statuses, _mismatches


@pytest.fixture
def database():
    """Opens a connection to a database of the reference setup as one of its accounts."""
    opened = []

    def connect(account, name="marites"):
        password = account.removeprefix("marites_")
        connection = psycopg.connect(
            host="127.0.0.1", port=15432, user=account, password=password, dbname=name, autocommit=True, connect_timeout=10)
        opened.append(connection)
        return connection

    yield connect
    for connection in opened:
        connection.close()


@pytest.fixture(scope="session")
def insert_only_tables():
    """The variant's table of each insert-only or append-only entity of the Marites database (DR-027)."""
    schema = json.loads((contract.SPEC / "model/data/entities.schema.json").read_text(encoding="utf-8"))
    entities = {
        name
        for name, entity in schema["$defs"].items()
        if entity.get("x-store") == "marites-database" and entity["x-write"] != "mutable"
    }
    assert entities == set(VARIANT["tables"]), "conformance.json must name the table of every insert-only and append-only entity"
    return VARIANT["tables"]
