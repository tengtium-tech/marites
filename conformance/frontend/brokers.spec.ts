// TC-A11Y-104, TC-A11Y-105, TC-A11Y-127: UXT-004, UXT-005 and UXT-027 on SCR-BROKERS, SCR-BROKER-EDIT and SCR-BROKER, with the
// keyboard alone and at 320 pixels. Each case makes its own virtual host and broker users on RabbitMQ 4.x, and deletes its
// broker profiles before it ends: a profile left behind would make SCR-QUEUES partial for the cases after it.
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { MAIN, OTHER_MASTER_KEY, WAYS, at, breakGlass, checkScreen, choose, fill, signInAs, use } from './marites'

const MANAGEMENT = 'http://127.0.0.1:15674/api' // rabbitmq-4, published for the cases (compose.yaml)
const BROKERS = '/api/v1/brokers'
// The permission table's rights and no more (SEC-020); NO_WRITE lacks exactly PERM-RMQ-003, as in the backend suite.
const FULL = { configure: '^marites\\..*', write: '.*', read: '.*' }
const NO_WRITE = { ...FULL, write: '^(marites\\..*|amq\\..*|q\\..*)$' }

async function management(method: string, path: string, body?: object) {
  const response = await fetch(MANAGEMENT + path, {
    method,
    headers: { authorization: `Basic ${btoa('conformance:conformance')}`, 'content-type': 'application/json' },
    body: body && JSON.stringify(body),
  })
  expect(response.ok, `${method} ${path}: ${response.status}`).toBe(true)
}

/** A virtual host holding the queue q.work bound to the exchange x.orders, and one broker user of it. */
async function brokerUser(rights: typeof FULL) {
  const vhost = `case-${randomUUID().slice(0, 12)}`
  const user = `user-${randomUUID().slice(0, 12)}`
  const password = `pw-${randomUUID()}`
  const v = encodeURIComponent(vhost)
  await management('PUT', `/vhosts/${v}`)
  await management('PUT', `/permissions/${v}/conformance`, { configure: '.*', write: '.*', read: '.*' })
  await management('PUT', `/exchanges/${v}/x.orders`, { type: 'fanout', durable: true })
  await management('PUT', `/queues/${v}/q.work`, { durable: true })
  await management('POST', `/bindings/${v}/e/x.orders/q/q.work`, {})
  await management('PUT', `/users/${user}`, { password, tags: 'policymaker' })
  await management('PUT', `/permissions/${v}/${user}`, rights)
  return {
    vhost, user, password,
    grant: (rights: typeof FULL) => management('PUT', `/permissions/${v}/${user}`, rights),
    close: () => management('DELETE', `/vhosts/${v}`),
    profile: (name: string) => ({
      name, provider: 'rabbitmq', environment: 'test',
      connection: { amqpUri: 'amqp://rabbitmq-4:5672', managementUri: 'http://rabbitmq-4:15672', vhost },
      secret: { kind: 'basic', values: { amqpUsername: user, amqpPassword: password, managementUsername: user, managementPassword: password } },
    }),
  }
}

/** Deletes the profile named `name` through `port`, if it is still there. */
async function deleteProfile(request: APIRequestContext, name: string, port = MAIN) {
  const headers = await breakGlass(request, port)
  const listed = await request.get(at(port, BROKERS))
  const profile = (await listed.json()).find((p: { name: string }) => p.name === name)
  if (profile) await request.delete(at(port, `${BROKERS}/${profile.id}`), { headers: { ...headers(), 'If-Match': `"${profile.revision}"` } })
}

const names = async (page: Page) => (await (await page.request.get(at(MAIN, BROKERS))).json()).map((p: { name: string }) => p.name)

/** The four fields of RabbitMQ's secret kind `basic` (model/providers.yaml), by their visible labels. */
async function fillSecret(page: Page, broker: { user: string }, password: string, keyboard: boolean) {
  await fill(page, page.getByLabel(/amqp user/i), broker.user, keyboard)
  await fill(page, page.getByLabel(/amqp password/i), password, keyboard)
  await fill(page, page.getByLabel(/management user/i), broker.user, keyboard)
  await fill(page, page.getByLabel(/management password/i), password, keyboard)
}

/** The error panel of DOC-UX §5.5 has the focus and shows `code`. */
async function expectError(page: Page, code: string) {
  const panel = page.getByRole('alert').filter({ hasText: code })
  await expect(panel).toBeVisible()
  expect(await panel.evaluate((p) => p.contains(document.activeElement)), 'the error panel has the focus').toBe(true)
}

for (const { way, keyboard, width } of WAYS) {
  test(`TC-A11Y-104 add a broker profile and read its preflight, ${way}`, async ({ page, request }) => {
    const broker = await brokerUser(FULL)
    const name = `broker-${randomUUID().slice(0, 8)}`
    try {
      await page.setViewportSize({ width, height: 900 })
      await signInAs(page, request, 'Admin')
      await page.goto(at(MAIN, '/brokers'))
      await expect(page.getByRole('heading', { name: 'Brokers', level: 1 })).toBeVisible()
      await checkScreen(page, 'SCR-BROKERS')

      await use(page, page.getByRole('link', { name: 'Add a broker' }).or(page.getByRole('button', { name: 'Add a broker' })), keyboard)
      await expect(page).toHaveURL(at(MAIN, '/brokers/new'))
      await checkScreen(page, 'SCR-BROKER-EDIT')
      await fill(page, page.getByLabel(/^(profile )?name$/i), name, keyboard)
      await choose(page, page.getByLabel(/provider/i), 'RabbitMQ', keyboard)
      await fill(page, page.getByLabel(/environment/i), 'test', keyboard)
      await fill(page, page.getByLabel(/amqp (uri|url|address)/i), 'amqp://rabbitmq-4:5672', keyboard)
      await fill(page, page.getByLabel(/management (api )?(uri|url|address)/i), 'http://rabbitmq-4:15672', keyboard)
      await fill(page, page.getByLabel(/virtual host|vhost/i), broker.vhost, keyboard)

      // FR-BRK-002.AC2: rejected credentials keep the form filled, and the error panel takes the focus.
      await fillSecret(page, broker, 'not-the-password', keyboard)
      const save = page.getByRole('button', { name: /^(save|add|create)/i })
      await use(page, save, keyboard)
      await expectError(page, 'ERR-BRK-004')
      await expect(page.getByLabel(/^(profile )?name$/i)).toHaveValue(name)
      await expect(page.getByLabel(/virtual host|vhost/i)).toHaveValue(broker.vhost)
      expect(await names(page), 'nothing is stored').not.toContain(name)
      await checkScreen(page, 'SCR-BROKER-EDIT, rejected credentials')

      // A 201 shows the preflight result before leaving the screen: one passing check per permission-table row.
      await fillSecret(page, broker, broker.password, keyboard)
      await use(page, save, keyboard)
      for (const row of ['PERM-RMQ-001', 'PERM-RMQ-002', 'PERM-RMQ-003', 'PERM-RMQ-004', 'PERM-RMQ-005']) {
        await expect(page.getByText(row).first()).toBeVisible()
      }
      expect(await names(page), 'the profile is stored').toContain(name)
      await checkScreen(page, 'SCR-BROKER-EDIT, preflight result')

      // SCR-BROKERS lists it with its readiness; SCR-BROKER shows it without its secret.
      await page.goto(at(MAIN, '/brokers'))
      await expect(page.getByText('Ready').first()).toBeVisible()
      await use(page, page.getByRole('link', { name }), keyboard)
      await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible()
      await expect(page.getByText('Ready').first()).toBeVisible()
      await expect(page.locator('body')).not.toContainText(broker.password)
      await checkScreen(page, 'SCR-BROKER')
    } finally {
      await deleteProfile(request, name)
      await broker.close()
    }
  })

  test(`TC-A11Y-105 fix a degraded feature: see the missing permission, then rerun preflight, ${way}`, async ({ page, request }) => {
    const broker = await brokerUser(NO_WRITE)
    const name = `broker-${randomUUID().slice(0, 8)}`
    try {
      const headers = await breakGlass(request)
      const created = await request.post(at(MAIN, BROKERS), { headers: headers(), data: broker.profile(name) })
      expect(created.status(), await created.text()).toBe(201)
      const { id, preflight } = await created.json()
      const failing = preflight.checks.find((c: { permissionRow: string }) => c.permissionRow === 'PERM-RMQ-003')
      expect(failing, 'the user lacks PERM-RMQ-003').toMatchObject({ result: 'fail' })

      await page.setViewportSize({ width, height: 900 })
      await signInAs(page, request, 'Admin')
      await page.goto(at(MAIN, `/brokers/${id}`))
      await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible()
      await expect(page.getByText('Some features unavailable').first()).toBeVisible()
      await expect(page.getByText('PERM-RMQ-003').first()).toBeVisible()
      await checkScreen(page, 'SCR-BROKER, degraded')

      // The failing check names the missing permission and the features it disables (FR-BRK-003.AC2).
      const run = page.getByRole('button', { name: /run preflight/i })
      await use(page, run, keyboard)
      await expect(page.getByText(failing.missing).first()).toBeVisible()
      for (const feature of failing.disablesFeatures) await expect(page.getByRole('main').getByText(new RegExp(feature, 'i')).first()).toBeVisible()
      await checkScreen(page, 'SCR-BROKER, failing check')

      // Grant it, then run preflight again: every check passes.
      await broker.grant(FULL)
      await use(page, run, keyboard)
      await expect(page.getByText('Ready').first()).toBeVisible()
      await expect(page.getByText('Some features unavailable')).toHaveCount(0)
      await expect(page.getByText(failing.missing)).toHaveCount(0)
      await checkScreen(page, 'SCR-BROKER, ready')
    } finally {
      await deleteProfile(request, name)
      await broker.close()
    }
  })

  test(`TC-A11Y-127 enter a broker's credentials again after a master-key loss, ${way}`, async ({ page, request }) => {
    const broker = await brokerUser(FULL)
    const name = `broker-${randomUUID().slice(0, 8)}`
    try {
      // DR-038: the profile's secret is stored under the other master key, which the main backend cannot open.
      const headers = await breakGlass(request, OTHER_MASTER_KEY)
      const created = await request.post(at(OTHER_MASTER_KEY, BROKERS), { headers: headers(), data: broker.profile(name) })
      expect(created.status(), await created.text()).toBe(201)
      const { id } = await created.json()

      await page.setViewportSize({ width, height: 900 })
      await signInAs(page, request, 'Admin')
      await page.goto(at(MAIN, `/brokers/${id}`))
      await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible()

      // NFR-SEC-004: the secret cannot be opened, so the broker is not reached and its credentials must be entered again.
      await use(page, page.getByRole('button', { name: /run preflight/i }), keyboard)
      await expectError(page, 'ERR-BRK-005')
      await expect(page.getByText('Credentials must be entered again').first()).toBeVisible()
      await checkScreen(page, 'SCR-BROKER, credentials required')

      await use(page, page.getByRole('button', { name: /enter credentials again/i }), keyboard)
      await fillSecret(page, broker, broker.password, keyboard)
      await use(page, page.getByRole('button', { name: /^save/i }), keyboard)
      await expect(page.getByText('Ready').first()).toBeVisible()
      await expect(page.getByText('Credentials must be entered again')).toHaveCount(0)
      await checkScreen(page, 'SCR-BROKER, credentials entered again')

      // Delete, with a typed name confirmation (DOC-UX SCR-BROKER).
      await use(page, page.getByRole('button', { name: /^delete/i }), keyboard)
      const dialog = page.getByRole('dialog')
      await expect(dialog).toBeVisible()
      const confirm = dialog.getByRole('button', { name: /^delete/i })
      await expect(confirm).toBeDisabled()
      await checkScreen(page, 'SCR-BROKER, delete confirmation')
      await fill(page, dialog.getByRole('textbox'), name, keyboard)
      await use(page, confirm, keyboard)
      await expect(page).toHaveURL(at(MAIN, '/brokers'))
      expect(await names(page), 'the profile is deleted').not.toContain(name)
    } finally {
      await deleteProfile(request, name)
      await broker.close()
    }
  })
}
