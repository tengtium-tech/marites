"""The harness of the backend suite (DOC-VERIFY §3). Started by conformance/run.py, which starts the compose setup first."""
import json
import os
import re
import time
import uuid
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
SECRETS = set()  # every secret the run gave Marites; TC-SEC-001 looks for them in everything the run produced
SEEN = []  # every response body and header the run received, and the output of each backend a case started
LAST = {"TC-CMN-902", "TC-SEC-001"}  # cases that judge what every other case produced


def pytest_configure(config):
    config.addinivalue_line("markers", "case(id): the TC- ID the test belongs to (DR-014)")


def pytest_collection_modifyitems(items):
    for item in items:
        if item.get_closest_marker("case") is None:
            raise pytest.UsageError(f"{item.nodeid} names no case")
    # TC-CMN-902 and TC-SEC-001 judge what every other case produced, so they run last.
    items.sort(key=lambda item: bool(LAST & set(item.get_closest_marker("case").args)))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    broker = getattr(item, "callspec", None) and item.callspec.params.get("rabbitmq")
    for case in item.get_closest_marker("case").args:  # a test may check more than one case
        if broker:  # one result entry per RabbitMQ version (DOC-VERIFY §4, §9; DR-034)
            case = f"{case} rabbitmq {RabbitMQ.version(broker)}"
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
        SEEN.append(response.text + "\n" + "\n".join(f"{k}: {v}" for k, v in response.headers.items()))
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


class RabbitMQ:
    """One RabbitMQ of the reference environment (DR-034). The seed user has every right; a case makes its own users."""
    PORTS = {"rabbitmq-3": 15673, "rabbitmq-4": 15674}
    _versions = {}

    def __init__(self, service):
        self.service = service
        self.admin = httpx.Client(base_url=f"http://127.0.0.1:{self.PORTS[service]}/api", auth=("conformance", "conformance"), timeout=30)
        self.vhost = f"case-{uuid.uuid4().hex[:12]}"
        self.passwords = {}
        self.admin.put(f"/vhosts/{self.vhost}").raise_for_status()
        self.admin.put(f"/permissions/{self.vhost}/conformance", json={"configure": ".*", "write": ".*", "read": ".*"}).raise_for_status()

    @classmethod
    def version(cls, service):
        if service not in cls._versions:
            overview = httpx.get(f"http://127.0.0.1:{cls.PORTS[service]}/api/overview", auth=("conformance", "conformance"), timeout=30)
            cls._versions[service] = overview.json()["rabbitmq_version"]
        return cls._versions[service]

    def user(self, configure, write, read, tags="policymaker"):
        """A user of this case's virtual host with exactly these permissions, and a password of its own (`passwords`)."""
        name = f"user-{uuid.uuid4().hex[:12]}"
        self.passwords[name] = f"pw-{uuid.uuid4().hex}"
        self.admin.put(f"/users/{name}", json={"password": self.passwords[name], "tags": tags}).raise_for_status()
        self.admin.put(f"/permissions/{self.vhost}/{name}", json={"configure": configure, "write": write, "read": read}).raise_for_status()
        return name

    def connection(self, **override):
        """The `connection` of a broker profile for this virtual host, as the backend reaches it."""
        return {"amqpUri": f"amqp://{self.service}:5672", "managementUri": f"http://{self.service}:15672", "vhost": self.vhost, **override}

    def secret(self, user, password=None):
        password = password or self.passwords.get(user, user)
        SECRETS.add(password)
        return {"kind": "basic", "values": {"amqpUsername": user, "amqpPassword": password, "managementUsername": user, "managementPassword": password}}

    def state(self):
        """What a case compares before and after to see that nothing changed (FR-BRK-003.AC3)."""
        names = lambda kind: sorted(e["name"] for e in self.admin.get(f"/{kind}/{self.vhost}").json())
        bindings = sorted((b["source"], b["destination"], b["routing_key"]) for b in self.admin.get(f"/bindings/{self.vhost}").json())
        queues = sorted((q["name"], q.get("messages", 0), q.get("consumers", 0)) for q in self.admin.get(f"/queues/{self.vhost}").json())
        return {"exchanges": names("exchanges"), "bindings": bindings, "queues": queues}

    def close(self):
        self.admin.delete(f"/vhosts/{self.vhost}")
        self.admin.close()


@pytest.fixture(params=["rabbitmq-3", "rabbitmq-4"])
def rabbitmq(request):
    """A `provider-integration` case runs once per RabbitMQ version, each in a virtual host of its own."""
    broker = RabbitMQ(request.param)
    yield broker
    broker.close()
