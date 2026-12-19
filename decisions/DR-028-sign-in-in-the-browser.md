---
id: DR-028
title: How the browser signs a person in, and what milestone M1 can prove
status: Decided
date: 2026-12-19
---

## Context

Planning milestone M1 showed four places where the spec cannot be carried out as written:

- DOC-API §3 says the web UI passes a nonce to the identity provider and gets an ID token back. It does not say how. The short way, an ID token returned straight in the address (the implicit flow), is now discouraged by both Google and Microsoft.
- `listSignInOptions` does not say where the web UI finds Microsoft Entra ID. An installation in a national cloud sets MARITES_ENTRA_AUTHORITY_URL (DR-015), but only the backend knows it. The conformance suite has the same problem with the mock OpenID provider.
- SEC-008 is listed in M1, but a confirmation token comes from a dry run, and the first dry run is built in M3.
- TC-IAM-003 and TC-CMN-905 call every API operation as every role. In M1 most operations are not built, and the spec does not say what they answer.

## Decision

Decided by the PO on 2026-12-19.

1. The contract of `signIn` stays: the web UI sends an ID token, and Marites needs no client secret. The web UI gets the token as follows:

   | Identity provider | How | Registered with the provider |
   |---|---|---|
   | Google | Google Identity Services: its own button, in a popup, with the nonce | The origin of MARITES_PUBLIC_URL, as an authorized JavaScript origin. For `localhost`, also `http://localhost`. No redirect URI |
   | Microsoft Entra ID | The authorization code flow with PKCE, run by the web UI, with the nonce. The answer comes back in the fragment of the address, so that the code reaches no server log | `<MARITES_PUBLIC_URL>/sign-in`, as a redirect URI of the type single-page application |

2. A nonce of `startSignIn` is used once. The web UI discards every token it received as soon as `signIn` has answered.
3. `SignInOptions.identityProviders[]` gains `authorityUrl`, for Microsoft Entra ID only: the value of MARITES_ENTRA_AUTHORITY_URL. The web UI reads the provider's addresses from the OpenID configuration of `<authorityUrl>/<tenantId>/v2.0`.
4. The page may load and call only what sign-in needs outside its own origin: the Google Identity Services script, frame and style when Google is used, and the Entra authority. The frontend image reads MARITES_ENTRA_AUTHORITY_URL too, with the same default, to allow that address.
5. In the frontend cases, Microsoft sign-in runs against the mock OpenID provider. Google's script always talks to Google, so the cases replace that one script with a stand-in that returns an ID token of the mock. The first real sign-in with each provider is checked by a person once per variant, and written down in the variant's documents.
6. SEC-008 and TC-SEC-108 move from M1 to M3.
7. An API operation that a variant has not built yet makes the same access decision as a built one (DOC-SECURITY §1, steps 1 to 4), before it looks at anything else in the request. A caller who is allowed gets `ERR-CMN-002`. In TC-IAM-003 and TC-CMN-905, "allowed" means any answer except `ERR-IAM-001` and `ERR-IAM-002`.

## Consequences

- An adopter stores and renews no client secret, so sign-in cannot stop because a secret expired.
- The sign-in page depends on a script of Google when Google sign-in is enabled. An installation that does not enable Google loads nothing from it.
- Each frontend contains two ways to sign in. Both end in the same `signIn` call.
- The access rules of all operations are checked in M1. A later milestone that builds an operation cannot forget them.
- A caller who is not allowed cannot learn which operations are built.

## Alternatives rejected

- **The backend exchanges the code.** One flow for both providers, no script of Google, and no token in the browser. It needs a client secret per provider, which each adopter would have to store and renew; an expired one locks everybody out except the break-glass admin. It would also change a decided contract.
- **The implicit flow for both.** The least code, but both providers advise against it, and the mock OpenID provider does not offer it.
- **Leave the access cases until every operation exists.** The access rules would stay unchecked until the last stage.
- **Answer 501 for an operation that is not built.** It needs a new error code that disappears again when v1 is complete.

## Affects

DOC-API §3; `contract/openapi.yaml` `SignInOptions`; DOC-SECURITY §1; DOC-ARCH §8; DOC-UX SCR-SIGN-IN; DOC-VERIFY §2, TC-IAM-003, TC-CMN-905; `delivery/milestones.yaml` M1 and M3. Version bump: minor.

## Supersedes (old set)

none
