import { defineConfig } from '@playwright/test'

export function localConfig(directory, fallbackPort, timeout = 60_000) {
  const port = Number(process.env.RESEARCHFLOW_TEST_PORT ?? fallbackPort)
  const baseURL = `http://127.0.0.1:${port}`

  return defineConfig({
    outputDir: '../test-results/' + directory,
    // One disposable server per invocation. The fixture resets its runs between tests.
    workers: 1,
    timeout,
    use: { baseURL, reducedMotion: 'reduce', viewport: { width: 1440, height: 950 } },
    webServer: {
      command: `uv run --project ../../../apps/api --locked ../../../apps/desktop/launch.py --serve --temporary --port ${port}`,
      url: baseURL + '/api/health',
      timeout: 60_000,
      reuseExistingServer: false,
    },
  })
}
