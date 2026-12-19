import { createHash, createSign, randomBytes } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import type { BrowserContext, Page, Route } from '@playwright/test'

// The identity providers of the reference setup, played in the browser (DR-032 point 4). The backend still verifies every
// ID token against the mock's published keys (DR-030).
const conformance = resolve(import.meta.dirname, '..')
const KEY = readFileSync(join(conformance, 'seed/mock-openid-key.pem'), 'utf8')
export const PUBLIC_URL = 'http://localhost:8080'
export const ENTRA = {
  authority: 'http://mock-openid:8080/entra',
  tenant: '00000000-0000-4000-8000-000000000001',
  clientId: 'conformance-entra',
}
const ENTRA_BASE = `${ENTRA.authority}/${ENTRA.tenant}/v2.0`

export const GOOGLE = { issuer: 'http://mock-openid:8080/google', clientId: 'conformance-google' }
export const BREAK_GLASS_SECRET = 'conformance-break-glass' // public, in compose.yaml

export interface Person {
  subject: string
  name?: string
  email?: string
  /** More claims in the ID token, such as a role claim that Marites must ignore (FR-IAM-002.AC2). */
  claims?: Record<string, unknown>
}

const b64url = (data: Buffer | string) => Buffer.from(data).toString('base64url')

/** The backend's clock: real time plus the shared offset (DR-017). */
function backendNow() {
  const folder = process.env.MARITES_CLOCK_DIR
  const offset = folder ? Number(readFileSync(join(folder, 'offset'), 'utf8').trim() || 0) : 0
  return Math.floor(Date.now() / 1000) + offset
}

export function idToken(issuer: string, audience: string, person: Person, nonce: string, extra: Record<string, unknown> = {}) {
  const now = backendNow()
  const header = b64url(JSON.stringify({ alg: 'RS256', typ: 'JWT', kid: 'conformance-1' }))
  const body = b64url(JSON.stringify({
    iss: issuer, aud: audience, sub: person.subject, nonce, iat: now, exp: now + 600,
    ...(person.name && { name: person.name }), ...(person.email && { email: person.email }), ...person.claims, ...extra,
  }))
  const signature = createSign('RSA-SHA256').update(`${header}.${body}`).sign(KEY)
  return `${header}.${body}.${b64url(signature)}`
}

/**
 * Answers the browser's requests to the mock's Microsoft Entra ID authority: the OpenID configuration, the authorization
 * endpoint and the token endpoint. A request that is not the one DR-028 describes is refused and listed in `refusals`.
 */
export async function playEntra(target: Page | BrowserContext, person: () => Person) {
  const refusals: string[] = []
  const codes = new Map<string, { nonce: string; challenge: string }>()
  const redirectUri = `${PUBLIC_URL}/sign-in`
  const cors = (route: Route) => ({ 'Access-Control-Allow-Origin': route.request().headers()['origin'] ?? PUBLIC_URL })
  const refuse = (route: Route, why: string) => {
    refusals.push(why)
    return route.fulfill({ status: 400, headers: cors(route), contentType: 'application/json', body: JSON.stringify({ error: 'invalid_request', error_description: why }) })
  }

  await target.route(`${ENTRA_BASE}/.well-known/openid-configuration`, (route) =>
    route.fulfill({
      headers: cors(route),
      json: {
        issuer: ENTRA_BASE,
        authorization_endpoint: `${ENTRA_BASE}/oauth2/v2.0/authorize`,
        token_endpoint: `${ENTRA_BASE}/oauth2/v2.0/token`,
        jwks_uri: `${ENTRA_BASE}/keys`,
      },
    }))

  await target.route(`${ENTRA_BASE}/oauth2/v2.0/authorize?*`, (route) => {
    const q = new URL(route.request().url()).searchParams
    const wrong = [
      q.get('client_id') !== ENTRA.clientId && 'client_id',
      q.get('response_type') !== 'code' && 'response_type',
      q.get('response_mode') !== 'fragment' && 'response_mode',
      q.get('redirect_uri') !== redirectUri && 'redirect_uri',
      !q.get('state') && 'state',
      !q.get('nonce') && 'nonce',
      q.get('code_challenge_method') !== 'S256' && 'code_challenge_method',
      !/^[A-Za-z0-9_-]{43}$/.test(q.get('code_challenge') ?? '') && 'code_challenge',
      !(q.get('scope') ?? '').split(' ').includes('openid') && 'scope',
    ].filter(Boolean)
    if (wrong.length) return refuse(route, `authorization request: ${wrong.join(', ')}`)
    const code = b64url(randomBytes(16))
    codes.set(code, { nonce: q.get('nonce')!, challenge: q.get('code_challenge')! })
    return route.fulfill({ status: 302, headers: { Location: `${redirectUri}#${new URLSearchParams({ code, state: q.get('state')! })}` } })
  })

  await target.route(`${ENTRA_BASE}/oauth2/v2.0/token`, (route) => {
    if (route.request().method() === 'OPTIONS') {
      return route.fulfill({ status: 204, headers: { ...cors(route), 'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'content-type' } })
    }
    const form = new URLSearchParams(route.request().postData() ?? '')
    const issued = codes.get(form.get('code') ?? '')
    codes.delete(form.get('code') ?? '') // a code works once
    const verifier = form.get('code_verifier') ?? ''
    const wrong = [
      route.request().method() !== 'POST' && 'method',
      form.get('grant_type') !== 'authorization_code' && 'grant_type',
      !issued && 'code',
      form.get('client_id') !== ENTRA.clientId && 'client_id',
      form.get('redirect_uri') !== redirectUri && 'redirect_uri',
      issued && b64url(createHash('sha256').update(verifier).digest()) !== issued.challenge && 'code_verifier',
    ].filter(Boolean)
    if (wrong.length || !issued) return refuse(route, `token request: ${wrong.join(', ')}`)
    const id_token = idToken(ENTRA_BASE, ENTRA.clientId, person(), issued.nonce, { tid: ENTRA.tenant })
    return route.fulfill({ headers: cors(route), json: { token_type: 'Bearer', id_token, scope: 'openid' } })
  })

  return refusals
}

/**
 * Replaces the script of Google Identity Services, which always talks to Google, with a stand-in that draws a "Sign in with
 * Google" button and answers with an ID token of the mock (DOC-VERIFY §2). It refuses, and lists in `refusals`, a page that
 * does not initialize it with Marites's client id and a nonce (DOC-API §3).
 */
export async function playGoogle(target: Page | BrowserContext, person: () => Person) {
  const refusals: string[] = []
  await target.exposeFunction('__maritesGoogleToken', (clientId: string, nonce: string) => {
    const wrong = [clientId !== GOOGLE.clientId && 'client_id', !nonce && 'nonce'].filter(Boolean)
    if (wrong.length) {
      refusals.push(`initialize: ${wrong.join(', ')}`)
      return null
    }
    return idToken(GOOGLE.issuer, GOOGLE.clientId, person(), nonce)
  })
  await target.route('https://accounts.google.com/gsi/client*', (route) =>
    route.fulfill({ contentType: 'text/javascript', body: GOOGLE_STAND_IN }))
  return refusals
}

const GOOGLE_STAND_IN = `(() => {
  let config = {}
  window.google = { accounts: { id: {
    initialize(given) { config = given },
    renderButton(parent) {
      const button = document.createElement('button')
      button.type = 'button'
      button.textContent = 'Sign in with Google'
      button.addEventListener('click', async () => {
        const credential = await window.__maritesGoogleToken(config.client_id ?? '', config.nonce ?? '')
        if (credential) config.callback({ credential, select_by: 'btn' })
      })
      parent.replaceChildren(button)
    },
    prompt() {}, cancel() {}, disableAutoSelect() {},
  } } }
})()`
