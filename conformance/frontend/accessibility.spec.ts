// TC-A11Y-001 and TC-A11Y-002 on every page of DOC-UX §2, built or a placeholder (DR-033).
import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { MAIN, PROVIDERS, at, checkScreen, play, signInAs } from './marites'

// The page routes of the screen inventory, read from the spec: a dialog or drawer has no route of its own.
const inventory = readFileSync(resolve(import.meta.dirname, '../../08-experience.md'), 'utf8')
const table = inventory.slice(inventory.indexOf('## 2. Screen inventory'), inventory.indexOf('## 3. Screens'))
const ROUTES = [...table.matchAll(/^\| (SCR-[A-Z-]+) \| ([^|]+) \| ([^|]+) \|/gm)]
  .filter(([, , , visible]) => !visible.includes('(signed out)'))
  .flatMap(([, screen, routes]) => [...routes.matchAll(/`(\/[^`]*)`/g)].map(([, route]) => ({ screen, path: route!.replace(/:[A-Za-z]+/g, randomUUID()) })))

test('TC-A11Y-001 the screen inventory is read from the spec', () => {
  expect(ROUTES.length, 'DOC-UX §2 lists the page routes').toBeGreaterThanOrEqual(19)
  expect(ROUTES.map((r) => r.screen)).toContain('SCR-USERS')
})

/** Every visible control of the page, in document (reading) order. */
const controls = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>('a[href], button, input, select, textarea, [tabindex]')]
      .filter((element) => element.tabIndex >= 0 && !element.matches(':disabled') && element.checkVisibility() && !element.closest('[inert]'))
      .map((element, index) => { element.dataset.a11yControl = String(index); return index }))

/**
 * NFR-A11Y-001.AC1 and the keyboard rules of DOC-UX §6: the audit passes, and Tab reaches every control in reading order,
 * each with a visible focus indicator (some style differs from the same control without focus).
 */
async function checkKeyboard(page: Page, screen: string) {
  await checkScreen(page, screen)
  const all = await controls(page)
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur())
  const reached: number[] = []
  for (let i = 0; i < all.length + 3 && reached.length < all.length; i++) {
    await page.keyboard.press('Tab')
    const step = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement | null
      const id = element?.dataset.a11yControl
      if (!element || id === undefined) return null
      const look = (e: HTMLElement) => {
        const s = getComputedStyle(e)
        return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.borderColor, s.backgroundColor, s.color, s.textDecorationLine].join('|')
      }
      const focused = look(element)
      element.blur()
      const unfocused = look(element)
      element.focus({ focusVisible: true } as FocusOptions)
      return { id: Number(id), visible: focused !== unfocused }
    })
    if (!step || reached.includes(step.id)) continue
    expect(step.visible, `control ${step.id} on ${screen} shows no focus indicator`).toBe(true)
    reached.push(step.id)
  }
  expect(reached, `Tab reaches every control of ${screen}, in reading order`).toEqual(all)
}

/** NFR-A11Y-002.AC1 and the reflow rules of DOC-UX §6: no horizontal page scrolling, the navigation in a menu. */
async function checkReflow(page: Page, screen: string, signedIn: boolean) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth), `horizontal page scrolling on ${screen}`).toBe(false)
  if (!signedIn) return
  await expect(page.getByRole('navigation'), `the navigation of ${screen} is collapsed at 320 pixels`).toBeHidden()
  await page.getByRole('button', { name: /menu/i }).click()
  await expect(page.getByRole('navigation')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth), `horizontal scrolling with the menu open on ${screen}`).toBe(false)
}

for (const [caseId, width] of [['TC-A11Y-001', 1280], ['TC-A11Y-002', 320]] as const) {
  const check = (page: Page, screen: string, signedIn: boolean) =>
    caseId === 'TC-A11Y-001' ? checkKeyboard(page, screen) : checkReflow(page, screen, signedIn)

  test(`${caseId} every page of the screen inventory, signed in as an Admin`, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 800 })
    await signInAs(page, request, 'Admin')
    for (const { screen, path } of ROUTES) {
      await page.goto(at(MAIN, path))
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await check(page, `${screen} (${path})`, true)
    }
  })

  test(`${caseId} the signed-out screens`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    const done = await play(page, { subject: `person-${randomUUID()}` })
    await page.goto(at(MAIN, '/sign-in'))
    await expect(page.getByRole('button', { name: PROVIDERS[0].button })).toBeVisible()
    await check(page, 'SCR-SIGN-IN', false)
    await page.getByRole('button', { name: PROVIDERS[0].button }).click()
    await expect(page).toHaveURL(at(MAIN, '/sign-in/refused'))
    await check(page, 'SCR-ACCESS-REFUSED', false)
    done()
  })
}
