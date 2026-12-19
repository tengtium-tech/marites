// The sign-in screens and the shell (DOC-UX §1, §2, SCR-SIGN-IN, SCR-ACCESS-REFUSED; DR-032).
import { expect, test } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { BREAK_GLASS_SECRET } from './identity-providers'
import { MAIN, NO_BREAK_GLASS, NO_ENTRA, NO_GOOGLE, PROVIDERS, at, checkScreen, map, navigation, play, signInWith, tabTo } from './marites'

const NOT_BUILT = 'This page is not available in this version of Marites yet.'

// DOC-UX §1 and §2: each navigation item and the capability of its screen.
const NAVIGATION: Record<string, string> = {
  Queues: 'queues.read', Reports: 'counts.read', Operations: 'audit.read', Audit: 'audit.read', Publish: 'operations.publish',
  Brokers: 'brokers.read', Users: 'users.manage', Storage: 'storage.manage', AI: 'ai.manage', Parameters: 'settings.manage',
  'My credentials': 'credentials.manage_own',
}

test.use({ permissions: ['clipboard-read', 'clipboard-write'] })

// ---------------------------------------------------------------- TC-IAM-001

test('TC-IAM-001 both identity providers are offered when enabled', async ({ page }) => {
  const done = await play(page, { subject: 'unused' })
  await page.goto(at(MAIN, '/sign-in'))
  for (const provider of PROVIDERS) await expect(page.getByRole('button', { name: provider.button })).toBeVisible()
  done()
})

for (const [port, enabled, disabled] of [[NO_GOOGLE, PROVIDERS[0], PROVIDERS[1]], [NO_ENTRA, PROVIDERS[1], PROVIDERS[0]]] as const) {
  test(`TC-IAM-001 only ${enabled.name} is offered when ${disabled.name} is disabled`, async ({ page }) => {
    const done = await play(page, { subject: 'unused' })
    const google: string[] = []
    page.on('request', (r) => { if (r.url().startsWith('https://accounts.google.com/')) google.push(r.url()) })
    await page.goto(at(port, '/sign-in'))
    await expect(page.getByRole('button', { name: enabled.button })).toBeVisible()
    await expect(page.getByRole('button', { name: disabled.button })).toHaveCount(0)
    if (disabled.kind === 'google') expect(google, 'nothing is loaded from Google when it is disabled').toEqual([])
    done()
  })
}

// ---------------------------------------------------------------- TC-IAM-002

for (const provider of PROVIDERS) {
  test(`TC-IAM-002 a person without a mapping is told what to send an Admin, ${provider.name}`, async ({ page }) => {
    const subject = `person-${randomUUID()}`
    const done = await play(page, { subject, name: 'Nobody Yet' })
    await page.goto(at(MAIN, '/sign-in'))
    await signInWith(page, provider, false)

    await expect(page).toHaveURL(at(MAIN, '/sign-in/refused'))
    await expect(page.getByText('You signed in, but you do not have access to Marites yet.')).toBeVisible()
    await expect(page.getByText(new RegExp(`${provider.name}|${provider.kind}`)).first()).toBeVisible()
    await expect(page.getByText(subject)).toBeVisible()
    await expect(page.getByText('Send these to a Marites Admin')).toBeVisible()
    await page.getByRole('button', { name: /copy/i }).click()
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(subject)
    const session = await page.request.get(at(MAIN, '/api/v1/auth/session'))
    expect(session.status(), 'no session is created').toBe(401)
    done()
  })

  test(`TC-IAM-002 the role is the mapping's, whatever the token claims, ${provider.name}`, async ({ page, request }) => {
    // Microsoft with a name in the mapping, Google with only an email: the header shows what there is (DR-032).
    const fields: Record<string, string> = provider.kind === 'microsoft_entra' ? { displayName: 'Vera Viewer' } : { email: 'vera@conformance.example' }
    const subject = await map(request, provider, 'Viewer', fields)
    const done = await play(page, { subject, name: 'Token Name', claims: { roles: ['Admin'], role: 'Admin', groups: ['Admin'] } })
    await page.goto(at(MAIN, '/sign-in'))
    await signInWith(page, provider, false)

    await expect(page.getByRole('heading', { name: 'Queues', level: 1 })).toBeVisible()
    const header = page.getByRole('banner')
    await expect(header.getByText('Viewer', { exact: true })).toBeVisible()
    await expect(header.getByText(Object.values(fields)[0]!, { exact: true })).toBeVisible()
    await expect(header.getByText('Token Name')).toHaveCount(0)

    const session = await (await page.request.get(at(MAIN, '/api/v1/auth/session'))).json()
    expect(session.principal.role).toBe('Viewer')
    const expected = Object.keys(NAVIGATION).filter((item) => session.capabilities.includes(NAVIGATION[item]))
    const links = await (await navigation(page)).getByRole('link').allInnerTexts()
    expect(links.map((l) => l.trim()).sort(), 'the navigation shows what the role allows').toEqual(expected.sort())
    done()
  })
}

// ---------------------------------------------------------------- TC-A11Y-101..103: UX tasks, keyboard alone and at 320 px

const WAYS = [{ way: 'with the keyboard alone', keyboard: true, width: 1280 }, { way: 'at 320 pixels', keyboard: false, width: 320 }]

for (const { way, keyboard, width } of WAYS) {
  for (const provider of PROVIDERS) {
    test(`TC-A11Y-101 sign in with ${provider.name}, ${way}`, async ({ page, request }) => {
      await page.setViewportSize({ width, height: 800 })
      const subject = await map(request, provider, 'Support', { displayName: 'Sam Support' })
      const done = await play(page, { subject })
      await page.goto(at(MAIN, '/'))
      await expect(page).toHaveURL(at(MAIN, '/sign-in'))
      await expect(page.getByRole('button', { name: provider.button })).toBeVisible()
      await checkScreen(page, 'SCR-SIGN-IN')
      await signInWith(page, provider, keyboard)

      // After sign-in: SCR-QUEUES, a placeholder until M2 (DR-032).
      await expect(page).toHaveURL(at(MAIN, '/queues'))
      await expect(page.getByRole('heading', { name: 'Queues', level: 1 })).toBeVisible()
      await expect(page.getByText(NOT_BUILT)).toBeVisible()
      await expect(page.getByRole('banner').getByText('Sam Support')).toBeVisible()
      await checkScreen(page, 'SCR-QUEUES')

      const signOut = page.getByRole('button', { name: 'Sign out' })
      if (keyboard) {
        await tabTo(page, signOut)
        await page.keyboard.press('Enter')
      } else {
        if (!(await signOut.isVisible())) await page.getByRole('button', { name: /menu/i }).click()
        await signOut.click()
      }
      await expect(page).toHaveURL(at(MAIN, '/sign-in'))
      expect((await page.request.get(at(MAIN, '/api/v1/auth/session'))).status()).toBe(401)
      done()
    })
  }

  test(`TC-A11Y-102 find out why access is refused and what to send an Admin, ${way}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    const subject = `person-${randomUUID()}`
    const done = await play(page, { subject })
    await page.goto(at(MAIN, '/sign-in'))
    await signInWith(page, PROVIDERS[0], keyboard)
    await expect(page).toHaveURL(at(MAIN, '/sign-in/refused'))
    await expect(page.getByText(subject)).toBeVisible()
    await checkScreen(page, 'SCR-ACCESS-REFUSED')

    const copy = page.getByRole('button', { name: /copy/i })
    const another = page.getByRole('button', { name: 'Sign in with another account' }).or(page.getByRole('link', { name: 'Sign in with another account' }))
    if (keyboard) {
      await tabTo(page, copy)
      await page.keyboard.press('Enter')
      expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(subject)
      await tabTo(page, another)
      await page.keyboard.press('Enter')
    } else {
      await copy.click()
      expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(subject)
      await another.click()
    }
    await expect(page).toHaveURL(at(MAIN, '/sign-in'))
    done()
  })

  test(`TC-A11Y-103 sign in as the break-glass admin, ${way}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    const done = await play(page, { subject: 'unused' })
    await page.goto(at(NO_BREAK_GLASS, '/sign-in'))
    await expect(page.getByRole('button', { name: 'Sign in with Microsoft' })).toBeVisible()
    await expect(page.getByText('Break-glass sign-in')).toHaveCount(0) // offered only when configured

    await page.goto(at(MAIN, '/sign-in'))
    const reveal = page.getByRole('button', { name: 'Break-glass sign-in' }).or(page.getByRole('link', { name: 'Break-glass sign-in' }))
    const secret = page.getByLabel(/secret/i)
    if (keyboard) {
      await tabTo(page, reveal)
      await page.keyboard.press('Enter')
      await tabTo(page, secret)
      await page.keyboard.type(BREAK_GLASS_SECRET)
      await page.keyboard.press('Enter')
    } else {
      await reveal.click()
      await secret.fill(BREAK_GLASS_SECRET)
      await secret.press('Enter')
    }

    await expect(page.getByRole('heading', { name: 'Queues', level: 1 })).toBeVisible()
    await expect(page.getByText('Break-glass session')).toBeVisible()
    await expect(page.getByRole('banner').getByText('Break-glass admin')).toBeVisible()
    await checkScreen(page, 'SCR-QUEUES, break-glass')
    done()
  })
}
