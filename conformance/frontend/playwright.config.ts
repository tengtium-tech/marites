import { defineConfig } from '@playwright/test'

// Started by conformance/run.py. The title of every test starts with its TC- ID (DR-014).
export default defineConfig({
  testDir: '.',
  workers: 1,
  timeout: 15 * 60_000,
  reporter: [['list'], ['json', { outputFile: process.env.MARITES_RESULTS }]],
})
