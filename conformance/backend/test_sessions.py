"""Milestone M1.2: sessions and the break-glass admin (DR-029 says what the setup adds for them)."""
import re
import secrets
from http.cookies import SimpleCookie

import contract
import pytest
from conftest import parameter

SECRET = "conformance-break-glass"  # the reference setup's, public (conformance/compose.yaml)
MAIN, NO_IDENTITY_PROVIDER, NO_BREAK_GLASS = 8080, 8081, 8082  # gateway ports (DR-029)
COOKIE = contract.OPENAPI["components"]["securitySchemes"]["session"]["name"]
OPEN = "00000000-0000-4000-8000-000000000000"  # stands for every path parameter


def problem(response, code):
    row = contract.ERRORS[code]
    assert response.status_code == row["status"], response.text
    assert response.json()["code"] == code


def every_operation():
    """Each (method, path) of the contract that needs a credential: all but the sign-in operations (`security: []`)."""
    for template, item in contract.OPENAPI["paths"].items():
        for method, operation in item.items():
            if method in ("get", "post", "put", "patch", "delete") and operation.get("security") != []:
                yield method.upper(), contract.BASE + re.sub(r"\{[^}]+\}", OPEN, template)


def call(client, method, path, headers):
    body = {} if method in ("POST", "PUT", "PATCH") else None
    return client.request(method, path, headers=headers, json=body)


class Session:
    """A signed-in break-glass admin. The cookie is sent by hand: it is Secure, and the suite talks plain HTTP to the gateway."""

    def __init__(self, response):
        assert response.status_code == 200, response.text
        self.body = response.json()
        cookie = SimpleCookie()
        for header in response.headers.get_list("set-cookie"):
            cookie.load(header)
        self.morsel = cookie[COOKIE]
        self.headers = {"Cookie": f"{COOKIE}={self.morsel.value}"}
        self.csrf = {**self.headers, "X-CSRF-Token": self.body["csrfToken"]}


def break_glass(client, secret=SECRET):
    return client.post(contract.BASE + "/auth/break-glass", json={"secret": secret})


def sign_in(client):
    return Session(break_glass(client))


@pytest.fixture
def attempt_window(clock):
    """A case that makes failed break-glass attempts leaves the next case a fresh attempt window (DR-029)."""
    yield
    clock(parameter("PRM-BREAK-GLASS-ATTEMPT-WINDOW") * 60 + 5)


def audit_ids(client, admin):
    response = client.get(contract.BASE + "/audit", params={"limit": 200}, headers=admin.headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def new_sign_in_records(client, admin, before):
    """Audit records of sign-ins written since `before`. A failed break-glass attempt may be recorded as either action."""
    seen = {record["id"] for record in before}
    return [r for r in audit_ids(client, admin) if r["id"] not in seen and r["action"] in ("break_glass_sign_in", "sign_in_refused")]


# ---------------------------------------------------------------- TC-IAM-004

@pytest.mark.case("TC-IAM-004")
def test_no_credential_is_refused_everywhere(api, evidence):
    """FR-IAM-004.AC1."""
    for method, path in every_operation():
        problem(call(api, method, path, {}), "ERR-IAM-001")


@pytest.mark.case("TC-IAM-004")
def test_a_tampered_signed_out_or_unknown_credential_is_refused_everywhere(api, evidence):
    """FR-IAM-004.AC2. Expired credentials: TC-IAM-007."""
    ended = sign_in(api)
    assert api.post(contract.BASE + "/auth/sign-out", headers=ended.csrf).status_code == 204
    live = sign_in(api)
    tampered = live.morsel.value[:-1] + ("A" if live.morsel.value[-1] != "A" else "B")
    credentials = {
        "tampered session": {"Cookie": f"{COOKIE}={tampered}", "X-CSRF-Token": live.body["csrfToken"]},
        "ended session": ended.csrf,
        "unknown delegated credential": {"Authorization": f"Bearer {secrets.token_urlsafe(32)}"},
    }
    for name, headers in credentials.items():
        evidence.append(f"-- {name}")
        for method, path in every_operation():
            problem(call(api, method, path, headers), "ERR-IAM-001")


# ---------------------------------------------------------------- TC-IAM-006

@pytest.mark.case("TC-IAM-006")
def test_break_glass_without_identity_providers_is_an_admin(api_on):
    """FR-IAM-006.AC1, on the backend with both identity providers disabled."""
    client = api_on(NO_IDENTITY_PROVIDER)
    options = client.get(contract.BASE + "/auth/options").json()
    assert options["identityProviders"] == [] and options["breakGlass"] is True
    principal = sign_in(client).body["principal"]
    assert principal["kind"] == "break_glass" and principal["role"] == "Admin"


@pytest.mark.case("TC-IAM-006")
def test_break_glass_is_off_without_a_secret(api_on):
    """FR-IAM-006.AC2, on the backend with no secret."""
    problem(break_glass(api_on(NO_BREAK_GLASS)), "ERR-IAM-004")


@pytest.mark.case("TC-IAM-006")
def test_a_wrong_secret_is_refused_and_audited(api, attempt_window):
    """FR-IAM-006.AC3."""
    admin = sign_in(api)
    before = audit_ids(api, admin)
    problem(break_glass(api, "not-the-secret"), "ERR-IAM-001")
    records = new_sign_in_records(api, admin, before)
    assert len(records) == 1 and records[0]["result"] == "refused", records


@pytest.mark.case("TC-IAM-006")
def test_the_correct_secret_is_refused_after_too_many_failures_until_the_window_passes(api, clock, attempt_window):
    """FR-IAM-006.AC4."""
    for _ in range(parameter("PRM-BREAK-GLASS-MAX-ATTEMPTS")):
        problem(break_glass(api, "not-the-secret"), "ERR-IAM-001")
    locked = break_glass(api)
    problem(locked, "ERR-IAM-006")
    assert int(locked.headers["Retry-After"]) >= 1
    clock(parameter("PRM-BREAK-GLASS-ATTEMPT-WINDOW") * 60 + 5)
    sign_in(api)


# ---------------------------------------------------------------- TC-IAM-007

@pytest.mark.case("TC-IAM-007")
def test_a_signed_out_session_is_refused(api):
    """FR-IAM-007.AC1."""
    session = sign_in(api)
    assert api.get(contract.BASE + "/auth/session", headers=session.headers).status_code == 200
    assert api.post(contract.BASE + "/auth/sign-out", headers=session.csrf).status_code == 204
    problem(api.get(contract.BASE + "/auth/session", headers=session.headers), "ERR-IAM-001")


@pytest.mark.case("TC-IAM-007")
def test_a_session_older_than_the_maximum_age_is_refused(api, clock):
    """FR-IAM-007.AC2. Every session of earlier cases expires here too: no case relies on one (DR-029)."""
    session = sign_in(api)
    clock(parameter("PRM-SESSION-MAX-AGE") * 3600 + 5)
    problem(api.get(contract.BASE + "/auth/session", headers=session.headers), "ERR-IAM-001")


# ---------------------------------------------------------------- TC-SEC-103

@pytest.mark.case("TC-SEC-103")
def test_the_session_cookie_carries_the_three_flags(api, evidence):
    morsel = sign_in(api).morsel
    evidence.append(f"flags: httponly={morsel['httponly']!r} secure={morsel['secure']!r} samesite={morsel['samesite']!r}")
    assert morsel["httponly"] and morsel["secure"] and morsel["samesite"].lower() == "lax"


@pytest.mark.case("TC-SEC-103")
def test_an_old_cookie_is_refused_after_sign_out_and_maximum_age(api, clock):
    signed_out, expired = sign_in(api), sign_in(api)
    api.post(contract.BASE + "/auth/sign-out", headers=signed_out.csrf)
    clock(parameter("PRM-SESSION-MAX-AGE") * 3600 + 5)
    for session in (signed_out, expired):
        problem(api.get(contract.BASE + "/auth/session", headers=session.headers), "ERR-IAM-001")


@pytest.mark.case("TC-SEC-103")
def test_an_old_cookie_is_refused_after_its_mapping_is_removed(api):
    from test_access import Person, remove  # milestone M1.4: people with identity mappings

    person = Person(api, "Viewer")
    assert remove(api, person.mapping).status_code == 204
    problem(api.get(contract.BASE + "/auth/session", headers=person.session.headers), "ERR-IAM-001")


# ---------------------------------------------------------------- TC-SEC-104

@pytest.mark.case("TC-SEC-104")
def test_a_state_change_needs_the_sessions_own_token(api):
    """Sign-out is the state change: it is refused, and the session still works."""
    session, other = sign_in(api), sign_in(api)
    for headers in (session.headers, {**session.headers, "X-CSRF-Token": other.body["csrfToken"]}):
        problem(api.post(contract.BASE + "/auth/sign-out", headers=headers), "ERR-IAM-001")
        assert api.get(contract.BASE + "/auth/session", headers=session.headers).status_code == 200
    assert api.post(contract.BASE + "/auth/sign-out", headers=session.csrf).status_code == 204


# ---------------------------------------------------------------- TC-SEC-109

@pytest.mark.case("TC-SEC-109")
def test_no_secret_means_no_break_glass(api_on):
    problem(break_glass(api_on(NO_BREAK_GLASS)), "ERR-IAM-004")


@pytest.mark.case("TC-SEC-109")
def test_the_limit_holds_across_processes_and_every_attempt_is_audited(api, api_on, clock, attempt_window):
    """DR-029: the count is shared, so failures on one backend lock the break-glass admin out of another."""
    admin = sign_in(api)
    before = audit_ids(api, admin)
    attempts = parameter("PRM-BREAK-GLASS-MAX-ATTEMPTS")
    for _ in range(attempts):
        problem(break_glass(api, "not-the-secret"), "ERR-IAM-001")
    problem(break_glass(api_on(NO_IDENTITY_PROVIDER)), "ERR-IAM-006")
    problem(break_glass(api), "ERR-IAM-006")
    records = new_sign_in_records(api, admin, before)
    assert len(records) == attempts + 2, records
    assert all(r["result"] == "refused" for r in records), records
    clock(parameter("PRM-BREAK-GLASS-ATTEMPT-WINDOW") * 60 + 5)
    after = sign_in(api)
    assert len(new_sign_in_records(api, after, before)) == attempts + 3


# ---------------------------------------------------------------- TC-SEC-121

@pytest.mark.case("TC-SEC-121")
def test_success_error_and_sign_in_responses_are_not_cached(api):
    for response in (
        api.get(contract.BASE + "/auth/options"),
        api.get(contract.BASE + "/auth/session"),
        break_glass(api),
    ):
        assert "no-store" in response.headers.get("cache-control", ""), response.request.url
