import { dataOnlyOcr, prepareRuntimeAssets } from './scripts/runtimeAssets.ts'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const resolveFile = (relative: string) => fileURLToPath(new URL(relative, import.meta.url))

export default defineConfig({
  plugins: [vue(), dataOnlyOcr()],
  publicDir: prepareRuntimeAssets(resolveFile('.')),
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{ name: 'zrender', test: /[\\/]node_modules[\\/]zrender[\\/]/ }],
        },
      },
    },
  },
  server: {
    host: '127.0.0.1',
    proxy: { '/api': { target: 'http://127.0.0.1:8765', changeOrigin: false } },
    fs: {
      allow: [
        resolveFile('.'),
        resolveFile('../../examples/augment/results.csv'),
        resolveFile('../../examples/baseline/results.csv'),
      ],
    },
  },
})
