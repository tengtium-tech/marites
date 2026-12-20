"""Broker profiles, the check before saving, preflight and features (FR-BRK-001 to 003, FR-CMN-002, SEC-020; DR-034, DR-035)."""
import uuid

import contract
import pika
import pytest
import yaml
from conftest import RabbitMQ
from test_access import Person, keyed
from test_sessions import problem, sign_in

PROVIDERS = yaml.safe_load((contract.SPEC / "model/providers.yaml").read_text(encoding="utf-8"))
ROWS = {row["id"]: row for row in PROVIDERS["permissions"] if row["id"].startswith("PERM-RMQ-")}
BROKERS = contract.BASE + "/brokers"

# The broker users of these cases, for a virtual host holding the queue `q.work` bound to the exchange `x.orders`.
# FULL holds exactly the permissions of the permission table (SEC-020): Marites's own resources are named `marites.`;
# the management API needs a management tag (any of management, monitoring, policymaker; decision 010 of react-csharp). Each LACKS user lacks exactly one row and keeps every other (FR-BRK-003.AC2).
M = r"marites\..*"
FULL = {"configure": f"^{M}", "write": ".*", "read": ".*", "tags": "policymaker"}
LACKS = {
    "PERM-RMQ-001": {**FULL, "tags": ""},                                  # no management tag: cannot use the management API
    "PERM-RMQ-002": {**FULL, "read": rf"^({M}|amq\..*|x\..*)$"},           # cannot read the queues
    "PERM-RMQ-003": {**FULL, "write": rf"^({M}|amq\..*|q\..*)$"},          # cannot write to the destination exchange
    "PERM-RMQ-004": {**FULL, "configure": "^$"},                           # cannot declare its own temporary queue
    "PERM-RMQ-005": {**FULL, "read": rf"^({M}|amq\..*|q\..*)$"},           # cannot read the exchange the queue is bound to
}


def user(broker, rights):
    return broker.user(rights["configure"], rights["write"], rights["read"], rights["tags"])


def declare(broker):
    """The case's queue and exchange, each with a message, so that a change to them would show."""
    connection = pika.BlockingConnection(pika.ConnectionParameters(
        "127.0.0.1", {"rabbitmq-3": 15675, "rabbitmq-4": 15676}[broker.service], broker.vhost, pika.PlainCredentials("conformance", "conformance")))
    channel = connection.channel()
    channel.exchange_declare("x.orders", "fanout", durable=True)
    channel.queue_declare("q.work", durable=True)
    channel.queue_bind("q.work", "x.orders")
    channel.basic_publish("x.orders", "", b"conformance")
    connection.close()


def create(api, admin, broker, secret, name=None, **connection):
    body = {"name": name or f"broker-{uuid.uuid4().hex[:8]}", "provider": "rabbitmq", "environment": "test",
            "connection": broker.connection(**connection), "secret": secret}
    return api.post(BROKERS, headers=keyed(admin.csrf), json=body)


def names(api, admin):
    response = api.get(BROKERS, headers=admin.headers)
    assert response.status_code == 200, response.text
    return {profile["name"] for profile in response.json()}


def checks(result):
    return {check["permissionRow"]: check for check in result["checks"]}


def assert_no_secret(responses, *secrets):
    """FR-BRK-001.AC1: no body, header or error holds any part of a secret (here: the password, and any 6 of its characters)."""
    for response in responses:
        seen = response.text + " ".join(f"{k}: {v}" for k, v in response.headers.items())
        for secret in secrets:
            for start in range(len(secret) - 5):
                assert secret[start:start + 6] not in seen, f"part of a secret in {response.request.method} {response.request.url}"


@pytest.fixture
def broker():
    """A `backend-http` case uses RabbitMQ 4.x only; the `provider-integration` cases use the `rabbitmq` fixture (DOC-VERIFY §4)."""
    one = RabbitMQ("rabbitmq-4")
    yield one
    one.close()


@pytest.mark.case("TC-BRK-001")
def test_an_admin_manages_a_profile_and_no_response_holds_its_secret(api, broker):
    admin = sign_in(api)
    password = f"pw-{uuid.uuid4().hex}"
    name = broker.user(f"^{M}", ".*", ".*")
    broker.admin.put(f"/users/{name}", json={"password": password, "tags": "policymaker"}).raise_for_status()
    seen = []

    created = create(api, admin, broker, broker.secret(name, password))
    seen.append(created)
    assert created.status_code == 201, created.text
    profile = created.json()
    path = f"{BROKERS}/{profile['id']}"
    assert profile["secretSource"] == "stored" and profile["secretKind"] == "basic" and "secret" not in profile

    seen.append(read := api.get(path, headers=admin.headers))
    assert read.status_code == 200 and read.headers["ETag"]
    seen.append(listed := api.get(BROKERS, headers=admin.headers))
    assert profile["id"] in {p["id"] for p in listed.json()}

    seen.append(updated := api.patch(path, headers={**keyed(admin.csrf), "If-Match": read.headers["ETag"]}, json={"environment": "staging"}))
    assert updated.status_code == 200, updated.text
    assert updated.json()["environment"] == "staging" and updated.json()["revision"] == profile["revision"] + 1

    # AC2: a stale revision changes nothing.
    seen.append(stale := api.patch(path, headers={**keyed(admin.csrf), "If-Match": read.headers["ETag"]}, json={"environment": "prod"}))
    problem(stale, "ERR-CMN-006")
    assert api.get(path, headers=admin.headers).json()["environment"] == "staging"

    # AC3: the same name twice.
    seen.append(twice := create(api, admin, broker, broker.secret(name, password), name=profile["name"]))
    problem(twice, "ERR-CMN-003")

    seen.append(deleted := api.delete(path, headers={**keyed(admin.csrf), "If-Match": updated.headers["ETag"]}))
    assert deleted.status_code == 204, deleted.text
    seen.append(gone := api.get(path, headers=admin.headers))
    problem(gone, "ERR-CMN-002")
    assert_no_secret(seen, password)


@pytest.mark.case("TC-BRK-002")
def test_an_unreachable_broker_is_not_saved(api, rabbitmq):
    admin = sign_in(api)
    name = f"broker-{uuid.uuid4().hex[:8]}"
    response = create(api, admin, rabbitmq, rabbitmq.secret(user(rabbitmq, FULL)), name=name,
                      amqpUri="amqp://nowhere.invalid:5672", managementUri="http://nowhere.invalid:15672")
    problem(response, "ERR-BRK-002")
    assert name not in names(api, admin)


@pytest.mark.case("TC-BRK-002")
def test_rejected_credentials_are_not_saved(api, rabbitmq):
    admin = sign_in(api)
    name = f"broker-{uuid.uuid4().hex[:8]}"
    response = create(api, admin, rabbitmq, rabbitmq.secret(user(rabbitmq, FULL), password="wrong-password"), name=name)
    problem(response, "ERR-BRK-004")
    assert name not in names(api, admin)


@pytest.mark.case("TC-BRK-002")
def test_a_missing_permission_is_saved_with_its_failing_check(api, rabbitmq):
    admin = sign_in(api)
    declare(rabbitmq)
    response = create(api, admin, rabbitmq, rabbitmq.secret(user(rabbitmq, LACKS["PERM-RMQ-002"])))
    assert response.status_code == 201, response.text
    assert checks(response.json()["preflight"])["PERM-RMQ-002"]["result"] == "fail"
    assert response.json()["readiness"] == "degraded"


def every_check_passes_with_the_table_permissions(api, rabbitmq):
    admin = sign_in(api)
    declare(rabbitmq)
    created = create(api, admin, rabbitmq, rabbitmq.secret(user(rabbitmq, FULL)))
    assert created.status_code == 201, created.text
    ran = api.post(f"{BROKERS}/{created.json()['id']}/preflight", headers=admin.csrf)
    assert ran.status_code == 200, ran.text
    assert set(checks(ran.json())) == set(ROWS), "one preflight check per permission-table row"
    assert {row: check["result"] for row, check in checks(ran.json()).items()} == dict.fromkeys(ROWS, "pass")
    assert api.get(f"{BROKERS}/{created.json()['id']}", headers=admin.headers).json()["readiness"] == "ready"


@pytest.mark.case("TC-BRK-003")
def test_a_user_with_every_table_permission_passes_every_check(api, rabbitmq):
    """FR-BRK-003.AC1."""
    every_check_passes_with_the_table_permissions(api, rabbitmq)


@pytest.mark.case("TC-SEC-120")
def test_the_table_permissions_and_no_more_are_enough(api, rabbitmq):
    """SEC-020's Check: FULL holds only the permission table's rights (FR-BRK-003.AC1)."""
    every_check_passes_with_the_table_permissions(api, rabbitmq)


@pytest.mark.case("TC-BRK-003")
@pytest.mark.parametrize("missing", sorted(LACKS))
def test_exactly_the_missing_row_fails_and_nothing_changes(api, rabbitmq, missing):
    """FR-BRK-003.AC2 and AC3."""
    admin = sign_in(api)
    declare(rabbitmq)
    created = create(api, admin, rabbitmq, rabbitmq.secret(user(rabbitmq, LACKS[missing])))
    assert created.status_code == 201, created.text
    before = rabbitmq.state()
    ran = api.post(f"{BROKERS}/{created.json()['id']}/preflight", headers=admin.csrf)
    assert ran.status_code == 200, ran.text
    found = checks(ran.json())
    assert {row: check["result"] for row, check in found.items()} == {row: "fail" if row == missing else "pass" for row in ROWS}
    assert found[missing].get("missing"), "the failing check names the missing permission"
    assert set(found[missing]["disablesFeatures"]) == set(ROWS[missing]["features"])
    assert rabbitmq.state() == before, "a preflight changes nothing but what it creates and removes"


@pytest.mark.case("TC-CMN-002")
def test_a_degraded_feature_is_reported_with_its_failing_check(api, broker):
    """FR-CMN-002.AC1: replay degraded (PERM-RMQ-003 fails), as a Support user's client sees it."""
    admin = sign_in(api)
    declare(broker)
    created = create(api, admin, broker, broker.secret(user(broker, LACKS["PERM-RMQ-003"])))
    assert created.status_code == 201, created.text
    support = Person(api, "Support")
    response = api.get(f"{BROKERS}/{created.json()['id']}/features", headers=support.session.headers)
    assert response.status_code == 200, response.text
    features = {f["feature"]: f for f in response.json()["features"]}
    assert features["replay"]["state"] == "degraded"
    assert "PERM-RMQ-003" in features["replay"]["failingChecks"]
    assert features["metadata"]["state"] == "available"


@pytest.mark.case("TC-CMN-002")
def test_a_viewer_is_told_no_recorded_operation_is_available(api):
    """FR-CMN-002.AC2."""
    viewer = Person(api, "Viewer")
    response = api.get(contract.BASE + "/capabilities", headers=viewer.session.headers)
    assert response.status_code == 200, response.text
    recorded = {"operations.peek", "operations.discard", "operations.replay", "operations.purge", "operations.publish"}
    assert not recorded & set(response.json()["capabilities"])
