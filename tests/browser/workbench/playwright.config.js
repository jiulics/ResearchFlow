import { defineConfig } from '@playwright/test'

const baseURL = 'http://127.0.0.1:18623'

export default defineConfig({
  outputDir: '../test-results/workbench',
  // One disposable server per invocation. The fixture resets its runs between tests.
  workers: 1,
  timeout: 60_000,
  use: { baseURL, reducedMotion: 'reduce', viewport: { width: 1440, height: 950 } },
  webServer: {
    command:
      'uv run --project ../../../apps/api --locked ../../../apps/desktop/launch.py --serve --temporary --port 18623',
    url: baseURL + '/api/health',
    timeout: 60_000,
    reuseExistingServer: false,
  },
})
