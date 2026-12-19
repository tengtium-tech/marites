import { expect, test } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'

const spec = resolve(import.meta.dirname, '../..')
const variantFile = process.env.MARITES_VARIANT_FILE!
const variant: { frontendBuild: string[] } = JSON.parse(readFileSync(variantFile, 'utf8'))

function run(command: string[], cwd: string) {
  const [program, ...args] = command
  const result = spawnSync(program!, args, { cwd, encoding: 'utf8', maxBuffer: 2 ** 26 })
  if (result.error) throw result.error
  return { exit: result.status, output: result.stdout + result.stderr }
}

test('TC-CMN-903 the frontend is built from the contract', () => {
  const copy = mkdtempSync(join(tmpdir(), 'marites-spec-'))
  try {
    cpSync(join(spec, 'contract'), join(copy, 'contract'), { recursive: true })
    const build = () => run(variant.frontendBuild.map((part) => part.replace('{spec}', copy)), dirname(variantFile))

    const first = build()
    expect(first.exit, first.output).toBe(0)

    // Every frontend reads this field: SCR-SIGN-IN offers the identity providers it lists.
    const contract = join(copy, 'contract/openapi.yaml')
    const renamed = readFileSync(contract, 'utf8').replaceAll('identityProviders', 'renamedIdentityProviders')
    writeFileSync(contract, renamed)
    const second = build()
    expect(second.exit, 'a build against a renamed field must fail').not.toBe(0)
    expect(second.output, 'it must fail because of that field').toContain('identityProviders')
  } finally {
    rmSync(copy, { recursive: true, force: true })
  }
})

test('TC-CMN-904 the generated contract blocks are current', () => {
  const check = run([process.env.PYTHON ?? 'python', 'tools/specgen_enums.py', '--check'], spec)
  expect(check.exit, check.output).toBe(0)
})
