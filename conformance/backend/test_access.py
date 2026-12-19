"""Milestone M1.4: the role matrix, identity mappings, delegated credentials and rate limits (DR-031).

People sign in through the mock OpenID provider (DR-030); the break-glass admin maps them.
"""
import re
import uuid

import contract
import pytest
import yaml
from conftest import parameter
from psycopg import sql
from test_identity_providers import map_person, sign_in_with, start, token
from test_sessions import OPEN, Session, problem, sign_in

ROLES = yaml.safe_load((contract.SPEC / "model/roles.yaml").read_text(encoding="utf-8"))
HOLDS = {role: set(row["holds"]) for role, row in ROLES["matrix"].items()}
NEVER = {channel: set(ROLES["channelRestrictions"][channel]["neverHolds"]) for channel in ("assistant", "mcp")}
BREAK_GLASS = HOLDS[ROLES["breakGlass"]["role"]] - set(ROLES["breakGlass"].get("neverHolds", []))
PROBLEM_FIELDS = set(contract.OPENAPI["components"]["schemas"]["Problem"]["properties"])


def operations():
    """(operationId, method, path, capability) of every operation that needs a capability (SEC-005)."""
    for template, item in contract.OPENAPI["paths"].items():
        for method, operation in item.items():
            if method in ("get", "post", "put", "patch", "delete") and operation["operationId"] not in ROLES["signInOperations"]:
                capability = ROLES["operations"][operation["operationId"]]
                yield operation["operationId"], method.upper(), contract.BASE + re.sub(r"\{[^}]+\}", OPEN, template), capability


def keyed(headers):
    return {**headers, "Idempotency-Key": str(uuid.uuid4())}


class Person:
    """A signed-in person with an identity mapping of the given role."""

    def __init__(self, api, role, provider="google"):
        self.subject = map_person(api, provider, role)
        self.provider = provider
        self.session = Session(sign_in_with(api, provider, token(provider, self.subject, start(api))))
        self.mapping = self.session.body["principal"]["identityMappingId"]

    def issue(self, api, **body):
        """An mcp delegated credential (the only channel a person issues; the assistant's come with the assistant)."""
        response = api.post(contract.BASE + "/me/delegated-credentials", headers=keyed(self.session.csrf), json={"label": "conformance", **body})
        assert response.status_code == 201, response.text
        return response.json()


def bearer(issued):
    return {"Authorization": f"Bearer {issued['credential']}"}


def use(api, issued):
    """A request with the credential to an operation every role holds on every channel (getCapabilities: queues.read)."""
    return api.get(contract.BASE + "/capabilities", headers=bearer(issued))


def call(api, method, path, headers):
    return api.request(method, path, headers=keyed(headers) if method != "GET" else headers,
                       json={} if method in ("POST", "PUT", "PATCH") else None)


def refused(response):
    """ERR-IAM-002 is a refusal; every other answer but ERR-IAM-001 is "allowed" (DR-028, TC-CMN-905)."""
    assert response.status_code != 401, response.text
    return response.status_code == 403 and response.json().get("code") == "ERR-IAM-002"


def check_matrix(api, headers, holds):
    wrong = [f"{operation_id}: {'refused' if refused(response) else 'allowed'}, expected {'allowed' if capability in holds else 'refused'}"
             for operation_id, method, path, capability in operations()
             for response in [call(api, method, path, headers)]
             if refused(response) == (capability in holds)]
    assert not wrong, "\n".join(wrong)


def audit(api, action):
    admin = sign_in(api)
    response = api.get(contract.BASE + "/audit", headers=admin.headers, params={"action": action, "limit": 200})
    assert response.status_code == 200, response.text
    return response.json()["items"]


def set_role(api, mapping, role):
    return api.patch(contract.BASE + f"/identity-mappings/{mapping}", headers=keyed(sign_in(api).csrf), json={"role": role})


def remove(api, mapping):
    return api.delete(contract.BASE + f"/identity-mappings/{mapping}", headers=keyed(sign_in(api).csrf))


# ---------------------------------------------------------------- TC-IAM-003

@pytest.mark.case("TC-IAM-003")
@pytest.mark.parametrize("role", HOLDS)
def test_each_role_gets_exactly_its_capabilities(api, role):
    """FR-IAM-003.AC1, on the ui channel. The mcp channel and the break-glass admin: TC-CMN-905."""
    check_matrix(api, Person(api, role).session.csrf, HOLDS[role])


@pytest.mark.case("TC-IAM-003")
def test_a_refusal_changes_nothing_but_its_audit_record(api):
    """FR-IAM-003.AC2; DR-031: the record is `access_refused`, naming the operation and the missing capability."""
    viewer = Person(api, "Viewer")
    subject = f"never-{uuid.uuid4().hex[:12]}"
    response = api.post(contract.BASE + "/identity-mappings", headers=keyed(viewer.session.csrf),
                        json={"identityProvider": "google", "subject": subject, "role": "Admin"})
    problem(response, "ERR-IAM-002")
    mappings = api.get(contract.BASE + "/identity-mappings", headers=sign_in(api).headers).json()
    assert subject not in {m["subject"] for m in mappings}
    records = [r for r in audit(api, "access_refused") if r["principal"].get("identityMappingId") == viewer.mapping]
    assert len(records) == 1, records
    assert (records[0]["result"], records[0]["errorCode"], records[0]["channel"]) == ("refused", "ERR-IAM-002", "ui")
    assert records[0]["details"] == {"operationId": "createIdentityMapping", "capability": "users.manage"}


@pytest.mark.case("TC-IAM-003")
def test_a_viewer_refused_a_body_gets_no_body(api):
    """FR-IAM-003.AC3: audit records carry what people did; a Viewer does not hold audit.read."""
    response = api.get(contract.BASE + "/audit", headers=Person(api, "Viewer").session.headers)
    problem(response, "ERR-IAM-002")
    assert set(response.json()) <= PROBLEM_FIELDS


# ---------------------------------------------------------------- TC-IAM-005

@pytest.mark.case("TC-IAM-005")
def test_a_new_mapping_gives_its_role_at_the_next_sign_in(api):
    """FR-IAM-005.AC1."""
    assert Person(api, "Support").session.body["principal"]["role"] == "Support"


@pytest.mark.case("TC-IAM-005")
def test_a_role_change_applies_to_the_next_request(api):
    """FR-IAM-005.AC2: Support holds audit.read, Viewer does not."""
    person = Person(api, "Support")
    assert api.get(contract.BASE + "/audit", headers=person.session.headers).status_code == 200
    assert set_role(api, person.mapping, "Viewer").json()["role"] == "Viewer"
    problem(api.get(contract.BASE + "/audit", headers=person.session.headers), "ERR-IAM-002")


@pytest.mark.case("TC-IAM-005")
def test_a_removed_mapping_ends_the_session_and_the_credentials(api):
    """FR-IAM-005.AC3."""
    person = Person(api, "Support")
    issued = person.issue(api)
    assert use(api, issued).status_code != 401
    assert remove(api, person.mapping).status_code == 204
    problem(api.get(contract.BASE + "/auth/session", headers=person.session.headers), "ERR-IAM-001")
    problem(use(api, issued), "ERR-IAM-001")


@pytest.mark.case("TC-IAM-005")
def test_the_last_admin_cannot_be_removed_or_demoted(api):
    """FR-IAM-005.AC4. The break-glass admin is not a mapping, so it does not count."""
    last = Person(api, "Admin").mapping
    admin = sign_in(api)
    for mapping in api.get(contract.BASE + "/identity-mappings", headers=admin.headers).json():
        if mapping["role"] == "Admin" and mapping["id"] != last:
            assert remove(api, mapping["id"]).status_code == 204
    problem(remove(api, last), "ERR-IAM-005")
    problem(set_role(api, last, "Viewer"), "ERR-IAM-005")
    remaining = {m["id"]: m["role"] for m in api.get(contract.BASE + "/identity-mappings", headers=admin.headers).json()}
    assert remaining[last] == "Admin"


# ---------------------------------------------------------------- TC-SEC-105

@pytest.mark.case("TC-SEC-105")
def test_every_operation_has_a_capability_or_is_a_sign_in_operation():
    """SEC-005 (its Check, the static part): nothing is allowed by being left out of the matrix."""
    every = [o["operationId"] for item in contract.OPENAPI["paths"].values() for m, o in item.items() if m in ("get", "post", "put", "patch", "delete")]
    left_out = [o for o in every if o not in ROLES["operations"] and o not in ROLES["signInOperations"]]
    assert not left_out, left_out


# ---------------------------------------------------------------- TC-SEC-106

@pytest.mark.case("TC-SEC-106")
def test_a_credential_is_shown_once_and_stored_only_as_a_hash(api, database):
    """SEC-006 (its Check): at least 256 bits; listing never shows it; no table holds it."""
    person = Person(api, "Viewer")
    issued = person.issue(api)
    assert issued["channel"] == "mcp" and len(issued["credential"]) >= 43  # 256 bits in base64url, or more in other encodings
    listed = api.get(contract.BASE + "/me/delegated-credentials", headers=person.session.headers).json()
    assert issued["id"] in {c["id"] for c in listed} and all("credential" not in c for c in listed)
    connection = database("marites_service")
    columns = connection.execute(
        "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public' "
        "AND data_type IN ('text', 'character varying', 'json', 'jsonb', 'bytea')").fetchall()
    found = [f"{table}.{column}" for table, column in columns
             if connection.execute(sql.SQL("SELECT 1 FROM {} WHERE position(%s in {}::text) > 0 LIMIT 1").format(
                 sql.Identifier(table), sql.Identifier(column)), [issued["credential"]]).fetchone()]
    assert not found, found


@pytest.mark.case("TC-SEC-106")
def test_a_revoked_credential_is_refused(api):
    """SEC-006 (its Check)."""
    person = Person(api, "Viewer")
    issued = person.issue(api)
    response = api.delete(contract.BASE + f"/me/delegated-credentials/{issued['id']}", headers=keyed(person.session.csrf))
    assert response.status_code == 204, response.text
    problem(use(api, issued), "ERR-IAM-001")


@pytest.mark.case("TC-SEC-106")
def test_an_expired_credential_is_refused(api, clock):
    """SEC-006 (its Check). The session is signed in again after the clock moves, so only the credential's age is tested."""
    issued = Person(api, "Viewer").issue(api, expiresInDays=1)
    clock(24 * 3600 + 1)
    problem(use(api, issued), "ERR-IAM-001")


@pytest.mark.case("TC-SEC-106")
def test_a_credential_is_never_longer_than_the_maximum_age(api):
    """SEC-006: PRM-DELEGATED-CREDENTIAL-MAX-AGE."""
    person = Person(api, "Viewer")
    response = api.post(contract.BASE + "/me/delegated-credentials", headers=keyed(person.session.csrf),
                        json={"label": "too long", "expiresInDays": parameter("PRM-DELEGATED-CREDENTIAL-MAX-AGE") + 1})
    problem(response, "ERR-CMN-001")


@pytest.mark.case("TC-SEC-106")
def test_a_credential_follows_its_users_role_now(api):
    """SEC-006 (its Check): a role change applies to the credential's next request."""
    person = Person(api, "Support")
    issued = person.issue(api)
    assert api.get(contract.BASE + "/audit", headers=bearer(issued)).status_code == 200
    set_role(api, person.mapping, "Viewer")
    problem(api.get(contract.BASE + "/audit", headers=bearer(issued)), "ERR-IAM-002")


@pytest.mark.case("TC-SEC-106")
def test_the_break_glass_admin_has_no_credentials_of_its_own(api):
    """SEC-006, DR-031."""
    admin = sign_in(api)
    response = api.post(contract.BASE + "/me/delegated-credentials", headers=keyed(admin.csrf), json={"label": "break-glass"})
    problem(response, "ERR-IAM-002")
    assert "credentials.manage_own" not in admin.body["capabilities"]


# ---------------------------------------------------------------- TC-SEC-107

@pytest.mark.case("TC-SEC-107")
def test_an_admins_mcp_credential_cannot_change_identity_mappings(api):
    """SEC-007 (its Check)."""
    person = Person(api, "Admin")
    issued = person.issue(api)
    response = api.post(contract.BASE + "/identity-mappings", headers=keyed(bearer(issued)),
                        json={"identityProvider": "google", "subject": f"mcp-{uuid.uuid4().hex[:12]}", "role": "Viewer"})
    problem(response, "ERR-IAM-002")
    problem(api.patch(contract.BASE + f"/identity-mappings/{person.mapping}", headers=keyed(bearer(issued)), json={"role": "Viewer"}),
            "ERR-IAM-002")


# ---------------------------------------------------------------- TC-SEC-122

@pytest.mark.case("TC-SEC-122")
def test_a_principal_above_the_rate_is_refused_and_another_is_not(api):
    """SEC-022 (its Check). The principal limited here is used for nothing else."""
    limit = parameter("PRM-API-RATE")
    busy, other = Person(api, "Viewer"), Person(api, "Viewer")
    answers = [api.get(contract.BASE + "/auth/session", headers=busy.session.headers) for _ in range(limit + 1)]
    assert all(a.status_code == 200 for a in answers[:limit - 2]), "refused before the limit"  # sign-in itself may count
    last = answers[-1]
    problem(last, "ERR-CMN-009")
    assert int(last.headers["Retry-After"]) > 0
    assert api.get(contract.BASE + "/auth/session", headers=other.session.headers).status_code == 200


# ---------------------------------------------------------------- TC-CMN-905

@pytest.mark.case("TC-CMN-905")
@pytest.mark.parametrize("role", HOLDS)
def test_each_roles_mcp_credential_follows_the_matrix_and_its_restrictions(api, role):
    """Each role on the mcp channel. The ui channel: TC-IAM-003. The assistant channel joins with the assistant (milestone M7):
    nothing issues its credentials before then."""
    check_matrix(api, bearer(Person(api, role).issue(api)), HOLDS[role] - NEVER["mcp"])


@pytest.mark.case("TC-CMN-905")
def test_the_break_glass_admin_follows_the_matrix(api):
    """The Admin row less `breakGlass.neverHolds` (DR-031), on the ui channel."""
    check_matrix(api, sign_in(api).csrf, BREAK_GLASS)
