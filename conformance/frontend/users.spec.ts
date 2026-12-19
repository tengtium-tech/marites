// TC-A11Y-116: UXT-016 on SCR-USERS (DOC-UX SCR-USERS, §6; DR-033), with the keyboard alone and at 320 pixels.
import { expect, test, type Locator, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { MAIN, at, checkScreen, signInAs, tabTo } from './marites'

interface Mapping { id: string; identityProvider: string; subject: string; role: string; displayName?: string; email?: string }

async function mappings(page: Page): Promise<Mapping[]> {
  const response = await page.request.get(at(MAIN, '/api/v1/identity-mappings'))
  expect(response.status()).toBe(200)
  return response.json()
}

/** The smallest element that shows the person and holds their Remove action: a table row, or a card at 320 pixels. */
const entryOf = (page: Page, subject: string) =>
  page.locator('tr, li, article, section, div').filter({ hasText: subject }).filter({ has: page.getByRole('button', { name: /remove/i }) }).last()

/** Activates `control`: with Tab and Enter, or with a click. */
async function use(page: Page, control: Locator, keyboard: boolean) {
  if (keyboard) {
    await tabTo(page, control)
    await page.keyboard.press('Enter')
  } else {
    await control.click()
  }
}

async function fill(page: Page, field: Locator, value: string, keyboard: boolean) {
  if (keyboard) {
    await tabTo(page, field)
    await page.keyboard.type(value)
  } else {
    await field.fill(value)
  }
}

/** A select or combobox: typing an option's first letters picks it, which works with the keyboard alone. */
async function choose(page: Page, field: Locator, option: string, keyboard: boolean) {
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

const WAYS = [{ way: 'with the keyboard alone', keyboard: true, width: 1280 }, { way: 'at 320 pixels', keyboard: false, width: 320 }]

for (const { way, keyboard, width } of WAYS) {
  test(`TC-A11Y-116 give a person a role, change it, remove it, ${way}`, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 900 })
    await signInAs(page, request, 'Admin')
    await page.goto(at(MAIN, '/users'))
    await expect(page.getByRole('heading', { name: 'Users', level: 1 })).toBeVisible()
    await checkScreen(page, 'SCR-USERS')

    // Add: identity provider, subject, role, and the optional display name (DR-033).
    const subject = `person-${randomUUID()}`
    await choose(page, page.getByLabel(/identity provider/i), 'Google', keyboard)
    await fill(page, page.getByRole('textbox', { name: /subject/i }), subject, keyboard)
    await fill(page, page.getByLabel(/display name|name/i).first(), 'Ada Added', keyboard)
    await choose(page, page.getByLabel(/^role/i).first(), 'Viewer', keyboard)
    await use(page, page.getByRole('button', { name: /^add/i }), keyboard)

    const entry = entryOf(page, subject)
    await expect(entry).toBeVisible()
    await expect(entry).toContainText('Ada Added')
    let added = (await mappings(page)).find((m) => m.subject === subject)
    expect(added, 'the mapping exists').toMatchObject({ identityProvider: 'google', role: 'Viewer', displayName: 'Ada Added' })
    await checkScreen(page, 'SCR-USERS, after adding')

    // Change the role.
    await choose(page, entry.getByRole('combobox'), 'Support', keyboard)
    const save = entry.getByRole('button', { name: /save|change|apply/i })
    if (await save.count()) await use(page, save, keyboard)
    await expect.poll(async () => (await mappings(page)).find((m) => m.subject === subject)?.role, { message: 'the role changes' }).toBe('Support')

    // Remove, with a confirmation that names the person (DOC-UX SCR-USERS); Escape first, which changes nothing (DOC-UX §6).
    const remove = entry.getByRole('button', { name: /remove/i })
    await use(page, remove, keyboard)
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await expect(dialog).toContainText('Ada Added')
    expect(await dialog.evaluate((d) => d.contains(document.activeElement)), 'the dialog has the focus').toBe(true)
    await checkScreen(page, 'SCR-USERS, remove confirmation')
    await page.keyboard.press('Escape')
    await expect(dialog).toBeHidden()
    expect(await remove.evaluate((b) => b === document.activeElement), 'the focus returns to Remove').toBe(true)
    expect((await mappings(page)).some((m) => m.subject === subject), 'Escape removes nothing').toBe(true)

    await use(page, remove, keyboard)
    await use(page, dialog.getByRole('button', { name: /remove/i }), keyboard)
    await expect(entryOf(page, subject)).toHaveCount(0)
    added = (await mappings(page)).find((m) => m.subject === subject)
    expect(added, 'the mapping is gone').toBeUndefined()
  })
}

test('TC-A11Y-116 a person without a name or email is named by identity provider and subject', async ({ page, request }) => {
  await signInAs(page, request, 'Admin')
  await page.goto(at(MAIN, '/users'))
  const subject = `person-${randomUUID()}`
  await choose(page, page.getByLabel(/identity provider/i), 'Microsoft Entra ID', false)
  await page.getByRole('textbox', { name: /subject/i }).fill(subject)
  await page.getByRole('button', { name: /^add/i }).click()
  await entryOf(page, subject).getByRole('button', { name: /remove/i }).click()
  // DR-033: "<identity provider> subject <subject>".
  await expect(page.getByRole('dialog')).toContainText(`Microsoft Entra ID subject ${subject}`)
  await page.getByRole('dialog').getByRole('button', { name: /remove/i }).click()
  await expect(entryOf(page, subject)).toHaveCount(0)
})
