"""Live queues and dead-letter queues (FR-QUE-001 to 005), and several brokers at once (FR-BRK-005, DR-037)."""
import subprocess
import time
import uuid

import contract
import httpx
import pika
import pytest
from conftest import RabbitMQ
from test_access import keyed
from test_brokers import FULL, user
from test_foundations import COMPOSE
from test_sessions import problem, sign_in

QUEUES = contract.BASE + "/queues"
AMQP = {"rabbitmq-3": 15675, "rabbitmq-4": 15676}
NAMESPACE = uuid.UUID("98c603a4-e603-4aed-83e2-2e115bbb37b7")  # DOC-DATA §3


@pytest.fixture
def broker():
    """A `backend-http` case uses RabbitMQ 4.x only (DOC-VERIFY §4)."""
    one = RabbitMQ("rabbitmq-4")
    yield one
    one.close()


def queue(broker, name, **arguments):
    broker.admin.put(f"/queues/{broker.vhost}/{name}", json={"durable": True, "arguments": arguments}).raise_for_status()


def exchange(broker, name, kind):
    broker.admin.put(f"/exchanges/{broker.vhost}/{name}", json={"type": kind, "durable": True}).raise_for_status()


def bind(broker, source, destination, key=""):
    broker.admin.post(f"/bindings/{broker.vhost}/e/{source}/q/{destination}", json={"routing_key": key}).raise_for_status()


def profile(api, admin, broker, environment="test"):
    body = {"name": f"broker-{uuid.uuid4().hex[:8]}", "provider": "rabbitmq", "environment": environment,
            "connection": broker.connection(), "secret": broker.secret(user(broker, FULL))}
    created = api.post(contract.BASE + "/brokers", headers=keyed(admin.csrf), json=body)
    assert created.status_code == 201, created.text
    return created.json()["id"]


def listed(api, admin, broker_id, **query):
    response = api.get(QUEUES, params={"brokerId": broker_id, "limit": 200, **query}, headers=admin.headers)
    assert response.status_code == 200, response.text
    return {q["displayName"]: q for q in response.json()["items"]}


def until(read, done, what, seconds=40):
    """RabbitMQ's management statistics and policies lag (DR-034): read again until they show."""
    deadline = time.monotonic() + seconds
    while True:
        value = read()
        if done(value):
            return value
        assert time.monotonic() < deadline, f"{what}: {value}"
        time.sleep(1)


def restart_backend(api):
    subprocess.run([*COMPOSE, "restart", "backend"], check=True, capture_output=True, timeout=180)
    until(lambda: _ready(api), bool, "the backend did not come back")
    return sign_in(api)


def _ready(api):
    """A plain client: the gateway answers 502 while the backend starts, which is not a response of Marites to check."""
    try:
        return httpx.get(f"{api.base_url}{contract.BASE}/auth/options", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


# ---------------------------------------------------------------- FR-QUE-001

@pytest.mark.case("TC-QUE-001")
def test_live_metadata_is_what_the_broker_reports(api, rabbitmq, evidence):
    admin = sign_in(api)
    queue(rabbitmq, "q.depth")
    queue(rabbitmq, "q.quiet")
    connection = pika.BlockingConnection(pika.ConnectionParameters(
        "127.0.0.1", AMQP[rabbitmq.service], rabbitmq.vhost, pika.PlainCredentials("conformance", "conformance")))
    try:
        channel = connection.channel()
        for n in range(7):
            channel.basic_publish("", "q.depth", f"message {n}".encode())
        for _ in range(2):  # consumers that take messages and never acknowledge: depth stays 7
            connection.channel().basic_consume("q.depth", lambda *_: None)
        id = profile(api, admin, rabbitmq)
        queues = until(lambda: listed(api, admin, id),
                       lambda q: q["q.depth"]["metadata"].get("depth") == 7 and q["q.depth"]["metadata"].get("consumers") == 2,
                       "depth 7 and 2 consumers (FR-QUE-001.AC1)")
        evidence.append(f"{rabbitmq.service}: q.depth {queues['q.depth']['metadata']}; q.quiet {queues['q.quiet']['metadata']}")
    finally:
        connection.close()
    # AC2: a value RabbitMQ does not report is absent, never 0: a queue nothing was ever published to has no rates.
    quiet = rabbitmq.admin.get(f"/queues/{rabbitmq.vhost}/q.quiet").json()
    if "publish_details" not in quiet.get("message_stats", {}):
        assert "inRatePerSecond" not in queues["q.quiet"]["metadata"]
    assert queues["q.depth"]["coordinates"] == {"vhost": rabbitmq.vhost, "queue": "q.depth"}


# ---------------------------------------------------------------- FR-QUE-002

def expected_id(broker_id, broker, name):
    return str(uuid.uuid5(NAMESPACE, f"{broker_id}\nrabbitmq\nvhost={broker.vhost};queue={name}"))


@pytest.mark.case("TC-QUE-002")
def test_a_queue_id_stays_the_same_and_is_read_directly(api, broker, evidence):
    """AC1's capture step waits for M4 (FR-CAP-001); the id is the hash of DOC-DATA §3, which has no input capture could change."""
    admin = sign_in(api)
    queue(broker, "q.stable")
    id = profile(api, admin, broker)
    first = listed(api, admin, id)["q.stable"]["id"]
    assert first == expected_id(id, broker, "q.stable")
    assert listed(api, admin, id)["q.stable"]["id"] == first

    admin = restart_backend(api)
    assert listed(api, admin, id)["q.stable"]["id"] == first
    direct = api.get(f"{QUEUES}/{first}", headers=admin.headers)  # AC2: no list first, after a restart
    assert direct.status_code == 200, direct.text
    assert (direct.json()["displayName"], direct.json()["brokerId"]) == ("q.stable", id)
    problem(api.get(f"{QUEUES}/{uuid.uuid4()}", headers=admin.headers), "ERR-BRK-002" if listed_unavailable(api, admin) else "ERR-CMN-002")
    evidence.append(f"queue id {first} before and after the restart")


def listed_unavailable(api, admin):
    """Brokers of earlier cases whose virtual host is gone cannot be read: an unknown id may then be on one of them (DR-037)."""
    response = api.get(QUEUES, params={"limit": 1}, headers=admin.headers)
    assert response.status_code == 200, response.text
    return bool(response.json().get("unavailableBrokers"))


# ---------------------------------------------------------------- FR-QUE-003

@pytest.mark.case("TC-QUE-003")
def test_dead_letter_queues_are_recognised_by_argument_and_by_policy(api, rabbitmq, evidence):
    admin = sign_in(api)
    exchange(rabbitmq, "x.dlx", "direct")
    queue(rabbitmq, "q.orders", **{"x-dead-letter-exchange": "x.dlx", "x-dead-letter-routing-key": "orders"})
    queue(rabbitmq, "q.orders.dead")
    bind(rabbitmq, "x.dlx", "q.orders.dead", "orders")
    exchange(rabbitmq, "x.pdlx", "fanout")
    queue(rabbitmq, "q.payments")
    queue(rabbitmq, "q.payments.dead")
    bind(rabbitmq, "x.pdlx", "q.payments.dead")
    rabbitmq.admin.put(f"/policies/{rabbitmq.vhost}/dead-letter", json={
        "pattern": r"^q\.payments$", "apply-to": "queues", "definition": {"dead-letter-exchange": "x.pdlx"}}).raise_for_status()
    queue(rabbitmq, "q.plain")

    id = profile(api, admin, rabbitmq)
    queues = until(lambda: listed(api, admin, id), lambda q: q["q.payments.dead"]["isDeadLetterQueue"], "the policy's dead-letter queue (AC2)")
    marked = sorted(name for name, q in queues.items() if q["isDeadLetterQueue"])
    evidence.append(f"{rabbitmq.service}: marked {marked}")
    assert marked == ["q.orders.dead", "q.payments.dead"]  # AC1 by argument, AC2 by policy
    assert sorted(listed(api, admin, id, deadLetterQueue="true")) == marked


# ---------------------------------------------------------------- FR-QUE-004

def override(api, admin, queue_id, revision, value):
    return api.put(f"{QUEUES}/{queue_id}/dead-letter-override", headers={**keyed(admin.csrf), "If-Match": f'"{revision}"'}, json={"value": value})


@pytest.mark.case("TC-QUE-004")
def test_an_admin_overrides_the_dead_letter_classification(api, broker, evidence):
    admin = sign_in(api)
    exchange(broker, "x.dlx", "fanout")
    queue(broker, "q.source", **{"x-dead-letter-exchange": "x.dlx"})
    queue(broker, "q.ruled")
    bind(broker, "x.dlx", "q.ruled")
    queue(broker, "q.unruled")
    id = profile(api, admin, broker)
    queues = listed(api, admin, id)
    ruled, unruled = queues["q.ruled"]["id"], queues["q.unruled"]["id"]
    assert (queues["q.ruled"]["isDeadLetterQueue"], queues["q.unruled"]["isDeadLetterQueue"]) == (True, False)

    read = api.get(f"{QUEUES}/{unruled}", headers=admin.headers)
    assert read.headers["ETag"] == '"0"'  # no setting yet (DR-037)
    problem(override(api, admin, unruled, 1, True), "ERR-CMN-006")
    marked = override(api, admin, unruled, 0, True)  # AC1
    assert marked.status_code == 200, marked.text
    assert (marked.json()["isDeadLetterQueue"], marked.json()["deadLetterOverride"], marked.headers["ETag"]) == (True, True, '"1"')
    unmarked = override(api, admin, ruled, 0, False)  # AC2
    assert unmarked.status_code == 200, unmarked.text

    admin = restart_backend(api)
    queues = listed(api, admin, id)
    assert (queues["q.unruled"]["isDeadLetterQueue"], queues["q.ruled"]["isDeadLetterQueue"]) == (True, False)
    assert sorted(listed(api, admin, id, deadLetterQueue="true")) == ["q.unruled"]

    cleared = override(api, admin, ruled, 1, None)  # the rule again; the setting is removed and the revision is 0
    assert cleared.status_code == 200, cleared.text
    assert (cleared.json()["isDeadLetterQueue"], cleared.headers["ETag"]) == (True, '"0"')

    audit = api.get(contract.BASE + "/audit", params={"action": "dead_letter_override_change", "brokerId": id, "limit": 50},
                    headers=admin.headers).json()["items"]
    assert sorted(r["queueId"] for r in audit) == sorted([unruled, ruled, ruled])
    evidence.append(f"{len(audit)} dead_letter_override_change records")


# ---------------------------------------------------------------- FR-QUE-005

@pytest.mark.case("TC-QUE-005")
def test_a_queue_without_dead_letter_routing_is_not_shown_as_zero(api, broker):
    admin = sign_in(api)
    queue(broker, "q.unrouted")
    queue(broker, "q.routed", **{"x-dead-letter-exchange": "x.dlx"})
    id = profile(api, admin, broker)
    queues = listed(api, admin, id)
    unrouted = queues["q.unrouted"]
    assert (unrouted["deadLetterMonitoring"], queues["q.routed"]["deadLetterMonitoring"]) == ("unavailable", "available")
    direct = api.get(f"{QUEUES}/{unrouted['id']}", headers=admin.headers).json()
    assert direct["deadLetterMonitoring"] == "unavailable"
    assert {key for key in direct if "deadletter" in key.lower()} <= {"isDeadLetterQueue", "deadLetterMonitoring", "deadLetterOverride"}
    assert not any("deadletter" in key.lower() for key in direct["metadata"])  # no dead-lettered count


# ---------------------------------------------------------------- FR-BRK-005

@pytest.mark.case("TC-BRK-005")
def test_one_unreachable_broker_does_not_affect_the_others(api, evidence):
    """The suite makes one broker unreachable by stopping its container (DR-037), and starts it again."""
    admin = sign_in(api)
    near, far = RabbitMQ("rabbitmq-4"), RabbitMQ("rabbitmq-3")
    try:
        queue(near, "q.near")
        queue(far, "q.far")
        near_id, far_id = profile(api, admin, near, "test"), profile(api, admin, far, "dr")
        far_queue = listed(api, admin, far_id)["q.far"]["id"]

        subprocess.run([*COMPOSE, "stop", "rabbitmq-3"], check=True, capture_output=True, timeout=120)
        try:
            assert "q.near" in listed(api, admin, near_id)
            # A stopped broker answers nothing: each read waits out MARITES_BROKER_TIMEOUT_SECONDS (DOC-ARCH §3), 30 by default.
            slow = 90
            problem(api.get(QUEUES, params={"brokerId": far_id}, headers=admin.headers, timeout=slow), "ERR-BRK-002")
            problem(api.get(f"{QUEUES}/{far_queue}", headers=admin.headers, timeout=slow), "ERR-BRK-002")
            everything = api.get(QUEUES, params={"limit": 200, "search": "q.near"}, headers=admin.headers, timeout=slow)
            assert everything.status_code == 200, everything.text
            assert [q["brokerId"] for q in everything.json()["items"]] == [near_id]
            unavailable = {u["brokerId"]: u["code"] for u in everything.json()["unavailableBrokers"]}
            assert unavailable.get(far_id) == "ERR-BRK-002" and near_id not in unavailable
            evidence.append(f"rabbitmq-3 stopped: {len(unavailable)} brokers named unavailable, the other's queue listed")
        finally:
            subprocess.run([*COMPOSE, "start", "rabbitmq-3"], check=True, capture_output=True, timeout=120)
            until(lambda: subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "marites-conformance-rabbitmq-3-1"],
                                         capture_output=True, text=True).stdout.strip(), lambda s: s == "healthy", "rabbitmq-3 healthy", 120)
        assert "q.far" in listed(api, admin, far_id)
    finally:
        near.close()
        far.close()
