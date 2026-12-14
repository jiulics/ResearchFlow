import { defineConfig } from '@playwright/test'

const site = 'http://127.0.0.1:18622'
export default defineConfig({
  outputDir: '../test-results/site',
  use: { baseURL: site, reducedMotion: 'reduce' },
  webServer: {
    command:
      'uv run --no-project python -m http.server 18622 --bind 127.0.0.1 --directory ../../../apps/site',
    url: site,
  },
})
