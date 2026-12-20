"""Secrets: encryption, where they come from, rotation and loss, and that they never leave (NFR-SEC-001 to 004, SEC-010 to 013;
DR-034, DR-036). The cases that start a backend of their own give it a Marites database of its own and a port of its own."""
import base64
import secrets as random
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import contract
import httpx
import pytest
import yaml
from conftest import SECRETS, SEEN, VARIANT, RabbitMQ
from test_brokers import BROKERS, FULL, create, user
from test_foundations import COMPOSE
from test_sessions import problem, sign_in

K1 = "Y29uZm9ybWFuY2Utc3VpdGUtbWFzdGVyLWtleS0zMmI="  # the reference setup's master key (conformance/compose.yaml)
PORT = 18091  # an own backend's API, published on the host while a case runs it
CONFIG = "/marites-config"  # where an own backend sees the case's configuration and reference files


def key():
    return base64.b64encode(random.token_bytes(32)).decode()


class OwnBackend:
    """A backend of the case's own, on a Marites database of its own (DR-034), started and stopped with `docker compose run`."""

    def __init__(self, database, evidence, folder=None):
        self.name = f"conformance_{uuid.uuid4().hex[:8]}"
        self.evidence = evidence
        self.folder = folder
        self.container = None
        admin = database("postgres", "postgres")
        admin.execute(f"CREATE DATABASE {self.name} OWNER marites_migration")

    def _env(self, master, previous=None, config=False):
        urls = {"MARITES_DATABASE_URL": "marites_service:service", "MARITES_DATABASE_MIGRATION_URL": "marites_migration:migration",
                "MARITES_DATABASE_MAINTENANCE_URL": "marites_maintenance:maintenance"}
        env = [f"{name}=postgresql://{account}@postgres:5432/{self.name}" for name, account in urls.items()]
        env += [f"MARITES_MASTER_KEY={master}", f"MARITES_MASTER_KEY_PREVIOUS={previous or ''}"]
        env += ["MARITES_TRUSTED_PROXIES=172.30.77.0/24"]  # the suite reaches it through Docker's published port, not the gateway (SEC-016)
        env += [f"MARITES_CONFIG_FILE={CONFIG}/marites.yaml"] if config else []
        options = [part for value in env for part in ("-e", value)]
        return options + (["-v", f"{self.folder}:{CONFIG}:ro"] if self.folder else [])

    def migrate(self, master, previous=None, config=False):
        run = subprocess.run([*COMPOSE, "run", "--rm", "--no-deps", "-T", *self._env(master, previous, config), "backend", "migrate"],
                             capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.evidence.append(f"migrate: exit {run.returncode}: {run.stdout}{run.stderr}")
        SEEN.append(run.stdout + run.stderr)
        assert run.returncode == 0, run.stdout + run.stderr
        return run.stdout + run.stderr

    def serve(self, master, previous=None, config=False):
        self.container = f"{self.name}_api"
        subprocess.run([*COMPOSE, "run", "-d", "--no-deps", "--name", self.container, "-p", f"127.0.0.1:{PORT}:8080",
                        *self._env(master, previous, config), "backend", "api"], check=True, capture_output=True, timeout=120)
        deadline = time.monotonic() + 60
        while True:
            try:
                if httpx.get(f"http://127.0.0.1:{PORT}{contract.BASE}/auth/options", timeout=5).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            assert time.monotonic() < deadline, f"the own backend did not start: {self.logs()}"
            time.sleep(1)

    def logs(self):
        return subprocess.run(["docker", "logs", self.container], capture_output=True, text=True, encoding="utf-8").stdout

    def stop(self):
        if self.container:
            output = self.logs()
            self.evidence.append(f"{self.container}: {output[-4000:]}")
            SEEN.append(output)
            subprocess.run(["docker", "rm", "-f", self.container], capture_output=True)
            self.container = None

    def close(self, database):
        self.stop()
        database("postgres", "postgres").execute(f"DROP DATABASE IF EXISTS {self.name} WITH (FORCE)")


@pytest.fixture
def own_backend(database, evidence):
    started = []

    def start(folder=None):
        started.append(OwnBackend(database, evidence, folder))
        return started[-1]

    yield start
    for backend in started:
        backend.close(database)


@pytest.fixture
def folder():
    with tempfile.TemporaryDirectory(prefix="marites-config-") as path:
        Path(path).chmod(0o755)  # created 0700 on Linux; the backend's container runs as another user
        yield Path(path)


@pytest.fixture
def broker():
    one = RabbitMQ("rabbitmq-4")
    yield one
    one.close()


def reference_values(broker, name):
    SECRETS.add(broker.passwords[name])
    return {"amqpUsername": name, "amqpPassword": broker.passwords[name], "managementUsername": name, "managementPassword": broker.passwords[name]}


def preflight(client, admin, id):
    return client.post(f"{BROKERS}/{id}/preflight", headers=admin.csrf)


def profile_named(client, admin, name):
    response = client.get(BROKERS, headers=admin.headers)
    assert response.status_code == 200, response.text
    return next(p for p in response.json() if p["name"] == name)


def write_config(folder, profiles):
    (folder / "marites.yaml").write_text(yaml.safe_dump({"brokerProfiles": profiles}), encoding="utf-8")


# ---------------------------------------------------------------- NFR-SEC-002, SEC-011

@pytest.mark.case("TC-SEC-002", "TC-SEC-111")
def test_a_literal_broker_secret_in_the_configuration_file_stops_startup(own_backend, folder, broker, evidence):
    """NFR-SEC-002.AC1: Marites refuses to start and names the setting, without its value (SEC-013)."""
    name = f"literal-{uuid.uuid4().hex[:8]}"
    password = f"pw-{uuid.uuid4().hex}"
    SECRETS.add(password)
    write_config(folder, [{"name": name, "provider": "rabbitmq", "environment": "test", "connection": broker.connection(),
                           "secret": {"kind": "basic", "values": {"amqpUsername": "marites", "amqpPassword": password,
                                                                  "managementUsername": "marites", "managementPassword": password}}}])
    own = own_backend(folder)
    run = subprocess.run([*COMPOSE, "run", "--rm", "--no-deps", "-T", *own._env(K1, config=True), "backend", "api"],
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    output = run.stdout + run.stderr
    evidence.append(f"exit {run.returncode}: {output}")
    SEEN.append(output)
    assert run.returncode != 0
    assert f"the broker profile '{name}'" in output
    assert password not in output


@pytest.mark.case("TC-SEC-002", "TC-SEC-111")
def test_a_profile_from_the_configuration_file_works_with_a_secret_reference(own_backend, folder, broker, api_on, evidence):
    """NFR-SEC-002.AC2, with the reference file read at each use and the change audited as Marites itself (DR-036)."""
    name = f"configured-{uuid.uuid4().hex[:8]}"
    rabbit_user = user(broker, FULL)
    (folder / "orders.yaml").write_text(yaml.safe_dump(reference_values(broker, rabbit_user)), encoding="utf-8")
    write_config(folder, [{"name": name, "provider": "rabbitmq", "environment": "test", "connection": broker.connection(),
                           "secret": {"kind": "basic", "reference": f"file:{CONFIG}/orders.yaml"}}])
    own = own_backend(folder)
    own.migrate(K1, config=True)
    own.serve(K1, config=True)
    client = api_on(PORT)
    admin = sign_in(client)

    profile = profile_named(client, admin, name)
    assert (profile["secretSource"], profile["secretKind"], profile["readiness"]) == ("reference", "basic", "unchecked")
    ran = preflight(client, admin, profile["id"])
    assert ran.status_code == 200, ran.text
    assert all(check["result"] == "pass" for check in ran.json()["checks"]), ran.text

    audit = client.get(contract.BASE + "/audit", params={"limit": 200}, headers=admin.headers).json()["items"]
    created = [r for r in audit if r["action"] == "broker_profile_change" and r.get("brokerId") == profile["id"]]
    assert [(r["principal"]["kind"], r["channel"]) for r in created] == [("system", "config")], created

    # A reference that can no longer be used puts the profile in credentials_required (DR-036), and works again when fixed.
    (folder / "orders.yaml").write_text("amqpUsername: only-one-field\n", encoding="utf-8")
    problem(preflight(client, admin, profile["id"]), "ERR-BRK-005")
    assert profile_named(client, admin, name)["readiness"] == "credentials_required"
    (folder / "orders.yaml").write_text(yaml.safe_dump(reference_values(broker, rabbit_user)), encoding="utf-8")
    assert preflight(client, admin, profile["id"]).status_code == 200
    assert profile_named(client, admin, name)["readiness"] == "ready"


# ---------------------------------------------------------------- NFR-SEC-003, NFR-SEC-004, SEC-012

def connections_created(broker):
    """RabbitMQ's count of connections ever opened; its statistics lag, so wait for them to settle (DR-034)."""
    time.sleep(6)
    return broker.admin.get("/overview").json()["churn_rates"]["connection_created"]


@pytest.mark.case("TC-SEC-003", "TC-SEC-004", "TC-SEC-112")
def test_a_rotated_key_keeps_profiles_working_and_a_lost_key_is_stated(own_backend, broker, api_on, evidence):
    """NFR-SEC-003.AC1, then NFR-SEC-004.AC1 (the notes of TC-SEC-003 and TC-SEC-004)."""
    k2, k3 = key(), key()
    own = own_backend()
    own.migrate(K1)
    own.serve(K1)
    client = api_on(PORT)
    admin = sign_in(client)
    created = create(client, admin, broker, broker.secret(user(broker, FULL)))
    assert created.status_code == 201, created.text
    id = created.json()["id"]
    own.stop()

    assert "Sealed 1 stored secrets again" in own.migrate(k2, previous=K1)  # SEC-012: rotation re-encrypts
    for master, previous in ((k2, K1), (k2, None)):
        own.serve(master, previous)
        admin = sign_in(client)
        ran = preflight(client, admin, id)
        evidence.append(f"serving with {'K2 and K1' if previous else 'K2 alone'}: {ran.status_code}")
        assert ran.status_code == 200, ran.text
        own.stop()

    # A key that opens nothing: Marites runs, states it, and reaches no broker for the profile.
    own.serve(k3)
    admin = sign_in(client)
    assert client.get(f"{BROKERS}/{id}", headers=admin.headers).json()["readiness"] == "credentials_required"
    assert "enter their credentials again" in own.logs()
    before = connections_created(broker)
    problem(preflight(client, admin, id), "ERR-BRK-005")
    assert connections_created(broker) == before, "a profile whose credentials must be entered again reached its broker"


# ---------------------------------------------------------------- SEC-010, NFR-SEC-001.AC2

def database_dump():
    run = subprocess.run([*COMPOSE, "exec", "-T", "postgres", "pg_dump", "-U", "postgres", "--data-only", "marites"],
                         capture_output=True, text=True, encoding="utf-8", timeout=120, check=True)
    return run.stdout


@pytest.mark.case("TC-SEC-110")
def test_a_stored_secret_is_encrypted_and_an_altered_one_is_refused(api, broker, database, evidence):
    """SEC-010's Check. The suite finds the secret's column itself: a bytea column of a mutable table, in the row that holds the
    profile's id."""
    admin = sign_in(api)
    rabbit_user = user(broker, FULL)
    created = create(api, admin, broker, broker.secret(rabbit_user))
    assert created.status_code == 201, created.text
    id = created.json()["id"]
    assert broker.passwords[rabbit_user] not in database_dump()  # NFR-SEC-001.AC2

    postgres = database("postgres")
    columns = postgres.execute(
        "SELECT b.table_name, b.column_name, u.column_name FROM information_schema.columns b "
        "JOIN information_schema.columns u ON u.table_schema = b.table_schema AND u.table_name = b.table_name AND u.data_type = 'uuid' "
        "WHERE b.table_schema = 'public' AND b.data_type = 'bytea'").fetchall()
    altered = 0
    for table, column, key_column in columns:
        if table in VARIANT["tables"].values():
            continue  # insert-only: never holds a secret, and refuses every change (INV-005)
        altered += postgres.execute(
            f'UPDATE "{table}" SET "{column}" = set_byte("{column}", length("{column}") - 1, get_byte("{column}", length("{column}") - 1) # 1) '
            f'WHERE "{key_column}" = %s AND "{column}" IS NOT NULL', (id,)).rowcount
    evidence.append(f"bytes altered: {altered}")
    assert altered == 1, "exactly one stored secret holds the profile's credentials"

    problem(api.post(f"{BROKERS}/{id}/preflight", headers=admin.csrf), "ERR-BRK-005")  # reported, not silently accepted
    assert api.get(f"{BROKERS}/{id}", headers=admin.headers).json()["readiness"] == "credentials_required"


# ---------------------------------------------------------------- NFR-SEC-001.AC1, SEC-013: runs last

@pytest.mark.case("TC-SEC-001", "TC-SEC-113")
def test_no_secret_appears_in_anything_the_run_produced(evidence):
    """Every response, every backend log line, the whole Marites database (audit records included): no secret, whole or in part.
    A part is any 12 characters of it: long enough that random identifiers in logs do not match by chance."""
    logs = subprocess.run([*COMPOSE, "logs", "--no-color", "backend", "backend-no-identity-provider", "backend-no-break-glass",
                           "backend-no-google", "backend-no-entra", "migrate"],
                          capture_output=True, text=True, encoding="utf-8", timeout=120).stdout
    produced = {"responses and own backends": "\n".join(SEEN), "backend logs": logs, "Marites database": database_dump()}
    evidence.append(f"{len(SECRETS)} secrets; " + ", ".join(f"{where}: {len(text)} characters" for where, text in produced.items()))
    assert SECRETS, "the run gave Marites no secret to look for"
    for secret in SECRETS:
        for start in range(max(1, len(secret) - 11)):
            part = secret[start:start + 12]
            for where, text in produced.items():
                assert part not in text, f"part of a secret in {where}"
