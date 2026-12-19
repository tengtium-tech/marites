"""The backend-http cases of milestone M0. Each runs its criterion as written in the owner doc."""
import subprocess

import contract
import httpx
import psycopg
import pytest
from psycopg import sql

BACKEND = "http://127.0.0.1:18080"
COMPOSE = ["docker", "compose", "-f", str(contract.SPEC / "conformance/compose.yaml"), "--profile", "core"]
SERVICE, MIGRATION, MAINTENANCE = "marites_service", "marites_migration", "marites_maintenance"


def refused(connection, statement):
    with pytest.raises(psycopg.Error) as error:
        connection.execute(statement)
    # A statement that is wrong in itself would fail too, and prove nothing.
    assert error.value.sqlstate not in ("42601", "42703", "42P01"), error.value
    return f"{connection.info.user}: {statement.as_string(connection)} -> {error.value.sqlstate} {error.value}"


def change_and_delete(connection, table):
    """An UPDATE that changes nothing, and a DELETE. Both must be refused even when the table is empty."""
    name = sql.Identifier(table)
    column = connection.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(name)).description[0].name
    return [
        sql.SQL("UPDATE {0} SET {1} = {1}").format(name, sql.Identifier(column)),
        sql.SQL("DELETE FROM {}").format(name),
    ]


@pytest.mark.case("TC-OPS-002")
def test_an_old_schema_is_refused_and_the_migration_step_is_named(database, evidence):
    """NFR-OPS-002.AC1. A database that was never migrated is the oldest schema there is."""
    admin = database("postgres", "postgres")
    admin.execute("DROP DATABASE IF EXISTS never_migrated")
    admin.execute("CREATE DATABASE never_migrated OWNER marites_migration")

    run = subprocess.run(
        [*COMPOSE, "run", "--rm", "--no-deps", "-T",
         "-e", "MARITES_DATABASE_URL=postgresql://marites_service:service@postgres:5432/never_migrated",
         "-e", "MARITES_DATABASE_MAINTENANCE_URL=postgresql://marites_maintenance:maintenance@postgres:5432/never_migrated",
         "backend", "all"],
        capture_output=True, text=True, encoding="utf-8", timeout=60)

    evidence.append(f"exit {run.returncode}: {run.stdout}{run.stderr}")
    assert run.returncode != 0
    assert "migrate" in run.stdout + run.stderr
    tables = database("postgres", "never_migrated").execute(
        "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema')").fetchone()[0]
    assert tables == 0, "serving must not change the schema"


@pytest.mark.case("TC-SEC-114")
def test_the_service_account_may_only_insert_and_select(database, insert_only_tables, evidence):
    """SEC-014, for every insert-only and append-only entity."""
    admin = database("postgres")
    for entity, table in insert_only_tables.items():
        held = {
            privilege
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")
            if admin.execute("SELECT has_table_privilege(%s, quote_ident(%s), %s)", (SERVICE, table, privilege)).fetchone()[0]
        }
        evidence.append(f"{entity}: {sorted(held)}")
        assert held == {"SELECT", "INSERT"}, entity


@pytest.mark.case("TC-SEC-114")
@pytest.mark.parametrize("entity", ["AuditRecord", "OperationRecord"])
def test_the_service_account_cannot_change_or_delete_a_record(database, insert_only_tables, evidence, entity):
    """FR-AUD-003.AC2"""
    service = database(SERVICE)
    for statement in change_and_delete(service, insert_only_tables[entity]):
        evidence.append(refused(service, statement))


@pytest.mark.case("TC-SEC-114")
def test_the_service_account_cannot_change_the_schema(database, insert_only_tables, evidence):
    service = database(SERVICE)
    table = sql.Identifier(insert_only_tables["AuditRecord"])
    for statement in (
        sql.SQL("CREATE TABLE conformance_extra (id int)"),
        sql.SQL("ALTER TABLE {} ADD COLUMN conformance_extra int").format(table),
        sql.SQL("DROP TABLE {}").format(table),
    ):
        evidence.append(refused(service, statement))


@pytest.mark.case("TC-SEC-115")
def test_the_migration_account_cannot_change_or_delete_a_record(database, insert_only_tables, evidence):
    """SEC-015. The migration account owns the tables, so only the triggers can refuse it."""
    migration = database(MIGRATION)
    for table in insert_only_tables.values():
        for statement in change_and_delete(migration, table):
            evidence.append(refused(migration, statement))


@pytest.mark.case("TC-SEC-115")
def test_the_maintenance_account_cannot_change_a_record(database, insert_only_tables, evidence):
    maintenance = database(MAINTENANCE)
    for table in insert_only_tables.values():
        evidence.append(refused(maintenance, change_and_delete(maintenance, table)[0]))


@pytest.mark.case("TC-SEC-116")
@pytest.mark.parametrize("headers", [
    {},
    # Forged: were they believed, the request would come from loopback or over TLS.
    {"X-Forwarded-For": "127.0.0.1", "X-Forwarded-Proto": "https"},
    {"X-Forwarded-For": "172.30.77.10", "X-Forwarded-Proto": "https"},
    {"Forwarded": "for=127.0.0.1;proto=https"},
])
def test_plain_http_from_an_untrusted_address_is_refused(evidence, headers):
    """SEC-016. The backend sees the address of the compose network's bridge, which is no trusted proxy."""
    try:
        response = httpx.get(BACKEND + contract.BASE + "/auth/options", headers=headers, timeout=10)
    except httpx.RemoteProtocolError as error:
        evidence.append(f"{headers}: connection closed: {error}")
    except httpx.ReadError as error:
        evidence.append(f"{headers}: connection reset: {error}")
    else:
        evidence.append(f"{headers}: {response.status_code}")
        assert 400 <= response.status_code < 500


@pytest.mark.case("TC-SEC-116")
def test_plain_http_from_a_trusted_proxy_is_accepted(api):
    assert api.get(contract.BASE + "/auth/options").status_code == 200


@pytest.mark.case("TC-CMN-906")
def test_a_valid_trace_is_continued(api):
    trace = "4bf92f3577b34da6a3ce929d0e0e4736"
    response = api.get(contract.BASE + "/auth/options", headers={"traceparent": f"00-{trace}-00f067aa0ba902b7-01"})
    assert response.headers["Correlation-Id"] == trace


@pytest.mark.case("TC-CMN-906")
def test_a_request_without_a_trace_starts_a_new_one(api):
    seen = {api.get(contract.BASE + "/auth/options").headers["Correlation-Id"] for _ in range(2)}
    assert len(seen) == 2, "each request starts its own trace"
    # Their form is checked on every response: see contract.py.


@pytest.mark.case("TC-CMN-902")
def test_every_response_matches_the_contract(api, contract_run, evidence):
    api.get(contract.BASE + "/auth/options")
    api.get(contract.BASE + "/no-such-operation")

    statuses, mismatches = contract_run
    evidence.append(f"{len(statuses)} responses checked: {sorted(set(statuses))}")
    assert 200 in statuses and 404 in statuses
    assert mismatches == []
