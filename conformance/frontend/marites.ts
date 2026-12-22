// Helpers shared by the frontend cases. The browser signs in through the stand-ins of identity-providers.ts; the backend
// verifies every ID token as in production.
import AxeBuilder from '@axe-core/playwright'
import { expect, type APIRequestContext, type Locator, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { BREAK_GLASS_SECRET, playEntra, playGoogle, type Person } from './identity-providers'

export const MAIN = 8080
export const NO_BREAK_GLASS = 8082
export const NO_GOOGLE = 8083
export const NO_ENTRA = 8084
export const OTHER_MASTER_KEY = 8085 // DR-038: same database, another master key
export const at = (port: number, path = '') => `http://localhost:${port}${path}`
export const PROVIDERS = [
  { kind: 'microsoft_entra', button: 'Sign in with Microsoft', name: 'Microsoft Entra ID' },
  { kind: 'google', button: 'Sign in with Google', name: 'Google' },
] as const
export type Provider = (typeof PROVIDERS)[number]

/** An Admin (the break-glass admin) creates an identity mapping. */
export async function map(request: APIRequestContext, provider: Provider, role: string, fields: Record<string, string> = {}) {
  const subject = `person-${randomUUID()}`
  const admin = await request.post(at(MAIN, '/api/v1/auth/break-glass'), { data: { secret: BREAK_GLASS_SECRET } })
  expect(admin.status(), await admin.text()).toBe(200)
  const made = await request.post(at(MAIN, '/api/v1/identity-mappings'), {
    headers: { 'X-CSRF-Token': (await admin.json()).csrfToken, 'Idempotency-Key': randomUUID() },
    data: { identityProvider: provider.kind, subject, role, ...fields },
  })
  expect(made.status(), await made.text()).toBe(201)
  await request.post(at(MAIN, '/api/v1/auth/sign-out'), { headers: { 'X-CSRF-Token': (await admin.json()).csrfToken } })
  return subject
}

/** Both identity providers answer for `person`; their refusals must stay empty. */
export async function play(page: Page, person: Person) {
  const refusals = [...(await playEntra(page, () => person)), ...(await playGoogle(page, () => person))]
  return () => expect(refusals, 'the stand-ins refused a request of the web UI').toEqual([])
}

/**
 * Presses Tab (or Shift+Tab, when `target` comes before the focus) until `target` or something inside it has the focus,
 * if it has not already: it is reachable in reading order.
 */
export async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  const back = await target.evaluate((element) =>
    !!document.activeElement && document.activeElement !== document.body && !element.contains(document.activeElement) &&
    !!(element.compareDocumentPosition(document.activeElement) & Node.DOCUMENT_POSITION_FOLLOWING))
  for (let i = 0; i < 500; i++) { // the Users table grows with every mapping the cases create
    if (await target.evaluate((element) => element.contains(document.activeElement))) return
    await page.keyboard.press(back ? 'Shift+Tab' : 'Tab')
  }
  throw new Error(`${target} cannot be reached with the Tab key`)
}

/** The automated WCAG 2.2 audit (NFR-A11Y-001.AC1) and, at 320 pixels, no horizontal page scrolling (NFR-A11Y-002.AC1). */
export async function checkScreen(page: Page, screen: string) {
  const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
  expect(audit.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' ')}`), `WCAG violations on ${screen}`).toEqual([])
  const scrolls = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(scrolls, `horizontal page scrolling on ${screen}`).toBe(false)
}

/** Opens a menu that hides the navigation on a narrow screen (DOC-UX §6), if there is one. */
export async function navigation(page: Page) {
  const nav = page.getByRole('navigation')
  if (!(await nav.isVisible())) await page.getByRole('button', { name: /menu/i }).click()
  await expect(nav).toBeVisible()
  return nav
}

export async function signInWith(page: Page, provider: Provider, keyboard: boolean) {
  const button = page.getByRole('button', { name: provider.button })
  if (keyboard) {
    await tabTo(page, button)
    await page.keyboard.press('Enter')
  } else {
    await button.click()
  }
}

/** A mapped person with `role` signs in with Microsoft (the stand-in) and lands on SCR-QUEUES. Returns their subject. */
export async function signInAs(page: Page, request: APIRequestContext, role: string, fields: Record<string, string> = {}) {
  const subject = await map(request, PROVIDERS[0], role, fields)
  const done = await play(page, { subject })
  await page.goto(at(MAIN, '/sign-in'))
  await page.getByRole('button', { name: PROVIDERS[0].button }).click()
  await expect(page).toHaveURL(at(MAIN, '/queues'))
  done()
  return subject
}

/** Activates `control`: with Tab and Enter, or with a click. */
export async function use(page: Page, control: Locator, keyboard: boolean) {
  if (keyboard) {
    await tabTo(page, control)
    await page.keyboard.press('Enter')
  } else {
    await control.click()
  }
}

export async function fill(page: Page, field: Locator, value: string, keyboard: boolean) {
  if (keyboard) {
    await tabTo(page, field)
    await page.keyboard.press('ControlOrMeta+a')
    await page.keyboard.type(value)
  } else {
    await field.fill(value)
  }
}

/** A select or combobox: typing an option's first letters picks it, which works with the keyboard alone. */
export async function choose(page: Page, field: Locator, option: string, keyboard: boolean) {
  if (keyboard) {
    await tabTo(page, field)
    await page.keyboard.type(option)
    if ((await field.evaluate((e) => e.tagName)) !== 'SELECT') await page.keyboard.press('Enter')
  } else if ((await field.evaluate((e) => e.tagName)) === 'SELECT') {
    await field.selectOption(option)
  } else {
    await field.click()
    await page.getByRole('option', { name: option, exact: true }).click()
  }
}

export const WAYS = [{ way: 'with the keyboard alone', keyboard: true, width: 1280 }, { way: 'at 320 pixels', keyboard: false, width: 320 }]

/** The break-glass admin signs in on `port` with `request`; returns the headers of a state-changing request. */
export async function breakGlass(request: APIRequestContext, port = MAIN) {
  const signedIn = await request.post(at(port, '/api/v1/auth/break-glass'), { data: { secret: BREAK_GLASS_SECRET } })
  expect(signedIn.status(), await signedIn.text()).toBe(200)
  const { csrfToken } = await signedIn.json()
  return () => ({ 'X-CSRF-Token': csrfToken, 'Idempotency-Key': randomUUID() })
}
