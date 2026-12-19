"""Milestone M1.3: sign-in with Google and Microsoft Entra ID, against the mock OpenID provider (DR-030).

The suite signs each ID token with the mock's public test key, so it can build the bad ones SEC-001 names.
"""
import os
import secrets
import time
import uuid
from pathlib import Path

import contract
import jwt
import pytest
from conftest import parameter
from cryptography.hazmat.primitives.asymmetric import rsa
from test_sessions import NO_IDENTITY_PROVIDER, Session, problem, sign_in

KEY = (contract.SPEC / "conformance/seed/mock-openid-key.pem").read_bytes()
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)  # for "bad signature"
TENANT = "00000000-0000-4000-8000-000000000001"  # conformance/compose.yaml
PROVIDERS = {  # issuer and audience the backend is configured with (conformance/compose.yaml)
    "google": ("http://mock-openid:8080/google", "conformance-google"),
    "microsoft_entra": (f"http://mock-openid:8080/entra/{TENANT}/v2.0", "conformance-entra"),
}


def backend_now():
    """The backends' time: the wall clock plus the shared offset the `clock` fixture moves (DR-029)."""
    return int(time.time()) + int((Path(os.environ["MARITES_CLOCK_DIR"]) / "offset").read_text(encoding="utf-8"))


def start(api):
    response = api.post(contract.BASE + "/auth/sign-in/start")
    assert response.status_code == 200, response.text
    return response.json()["nonce"]


def token(provider, subject, nonce, key=KEY, **claims):
    issuer, audience = PROVIDERS[provider]
    now = backend_now()
    body = {"iss": issuer, "aud": audience, "sub": subject, "nonce": nonce, "iat": now, "exp": now + 600,
            "email": f"{subject}@conformance.example", "name": subject}
    if provider == "microsoft_entra":
        body["tid"] = TENANT
    body.update(claims)
    return jwt.encode(body, key, algorithm="RS256", headers={"kid": "conformance-1"})


def sign_in_with(api, provider, id_token):
    return api.post(contract.BASE + "/auth/sign-in", json={"identityProvider": provider, "idToken": id_token})


def map_person(api, provider, role, subject=None, **fields):
    """An Admin (the break-glass admin) creates an identity mapping. Returns the subject."""
    subject = subject or f"person-{secrets.token_hex(6)}"
    admin = sign_in(api)
    response = api.post(contract.BASE + "/identity-mappings", headers={**admin.csrf, "Idempotency-Key": str(uuid.uuid4())},
                        json={"identityProvider": provider, "subject": subject, "role": role, **fields})
    assert response.status_code == 201, response.text
    return subject


# ---------------------------------------------------------------- TC-IAM-001

@pytest.mark.case("TC-IAM-001")
def test_both_identity_providers_are_offered_when_enabled(api):
    """FR-IAM-001.AC1, the backend part."""
    options = api.get(contract.BASE + "/auth/options").json()
    assert sorted(p["kind"] for p in options["identityProviders"]) == sorted(PROVIDERS)


@pytest.mark.case("TC-IAM-001")
@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_disabled_identity_provider_is_not_offered_and_refused(api_on, provider):
    """FR-IAM-001.AC2, AC3, the backend part. The backend on 8081 has both identity providers disabled (DR-029)."""
    client = api_on(NO_IDENTITY_PROVIDER)
    assert client.get(contract.BASE + "/auth/options").json()["identityProviders"] == []
    problem(sign_in_with(client, provider, token(provider, "anyone", start(client))), "ERR-IAM-004")


# ---------------------------------------------------------------- TC-IAM-002

@pytest.mark.case("TC-IAM-002")
@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_person_without_a_mapping_is_refused_and_told_what_to_map(api, provider):
    """FR-IAM-002.AC1, AC3."""
    subject = f"unmapped-{secrets.token_hex(6)}"
    response = sign_in_with(api, provider, token(provider, subject, start(api)))
    problem(response, "ERR-IAM-002")
    assert (response.json()["identityProvider"], response.json()["subject"]) == (provider, subject)
    assert "set-cookie" not in response.headers


@pytest.mark.case("TC-IAM-002")
@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_role_comes_from_the_mapping_not_the_token(api, provider):
    """FR-IAM-002.AC2, AC3."""
    subject = map_person(api, provider, "Viewer")
    session = Session(sign_in_with(api, provider, token(provider, subject, start(api), roles=["Admin"], role="Admin")))
    assert session.body["principal"]["kind"] == "user"
    assert session.body["principal"]["role"] == "Viewer"
    assert api.get(contract.BASE + "/auth/session", headers=session.headers).json()["principal"]["role"] == "Viewer"
    # The role is in force, not only reported: a Viewer cannot map anyone, itself as Admin included (SEC-005).
    response = api.post(contract.BASE + "/identity-mappings", headers={**session.csrf, "Idempotency-Key": str(uuid.uuid4())},
                        json={"identityProvider": provider, "subject": subject + "-admin", "role": "Admin"})
    problem(response, "ERR-IAM-002")


# ---------------------------------------------------------------- TC-SEC-101

BAD = {
    "a bad signature": lambda p, s, n: token(p, s, n, key=OTHER_KEY),
    "a wrong issuer": lambda p, s, n: token(p, s, n, iss="http://mock-openid:8080/someone-else"),
    "a wrong audience": lambda p, s, n: token(p, s, n, aud="someone-else"),
    "a past expiry": lambda p, s, n: token(p, s, n, iat=backend_now() - 1200, exp=backend_now() - 600),
    "a wrong nonce": lambda p, s, n: token(p, s, secrets.token_urlsafe(16)),
}


@pytest.mark.case("TC-SEC-101")
@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("bad", BAD)
def test_a_bad_token_is_refused(api, provider, bad):
    """SEC-001 (its Check), for a mapped person, so only the bad part can be the reason."""
    subject = map_person(api, provider, "Viewer")
    response = sign_in_with(api, provider, BAD[bad](provider, subject, start(api)))
    problem(response, "ERR-IAM-001")
    assert "set-cookie" not in response.headers


@pytest.mark.case("TC-SEC-101")
@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_nonce_is_used_once(api, provider):
    """SEC-001, DR-030: a replayed token is refused, even though the first sign-in succeeded."""
    subject = map_person(api, provider, "Viewer")
    id_token = token(provider, subject, start(api))
    Session(sign_in_with(api, provider, id_token))
    problem(sign_in_with(api, provider, id_token), "ERR-IAM-001")


@pytest.mark.case("TC-SEC-101")
def test_a_nonce_expires(api, clock):
    """SEC-001, DR-030: PRM-SIGN-IN-NONCE-MAX-AGE."""
    subject = map_person(api, "google", "Viewer")
    nonce = start(api)
    clock(parameter("PRM-SIGN-IN-NONCE-MAX-AGE") * 60 + 1)
    problem(sign_in_with(api, "google", token("google", subject, nonce)), "ERR-IAM-001")


@pytest.mark.case("TC-SEC-101")
def test_a_token_of_one_identity_provider_is_refused_as_the_other(api):
    """SEC-001: issuer and audience are those of the identity provider named in the request."""
    subject = map_person(api, "microsoft_entra", "Viewer", subject=f"both-{secrets.token_hex(6)}")
    map_person(api, "google", "Viewer", subject=subject)
    problem(sign_in_with(api, "microsoft_entra", token("google", subject, start(api))), "ERR-IAM-001")


# ---------------------------------------------------------------- TC-SEC-102

@pytest.mark.case("TC-SEC-102")
@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_matching_email_with_another_subject_is_refused(api, provider):
    """SEC-002 (its Check)."""
    email = f"mapped-{secrets.token_hex(6)}@conformance.example"
    map_person(api, provider, "Admin", email=email)
    other = f"other-{secrets.token_hex(6)}"
    response = sign_in_with(api, provider, token(provider, other, start(api), email=email))
    problem(response, "ERR-IAM-002")
    assert response.json()["subject"] == other
