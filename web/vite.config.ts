// The App is built into the Python package, where the API server serves
// it: index.html, the manifest, the icons, and the hashed files under
// assets/. That folder is build output, and is never committed.

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  base: '/',
  build: {
    outDir: '../src/theophilus/app_files',
    emptyOutDir: true,
    assetsDir: 'assets',
    target: 'es2022',
    sourcemap: false,
    modulePreload: { polyfill: false },
  },
  test: {
    environment: 'jsdom',
    include: ['tests/unit/**/*.test.ts'],
    setupFiles: ['tests/unit/setup.ts'],
    // The stylesheet, which a unit test reads whole as text.
    css: { include: [/\/src\/styles\.css/] },
  },
})
