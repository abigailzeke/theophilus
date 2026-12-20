// The App is built into the Python package, where the API server serves
// it: index.html, the manifest, the icons, and the hashed files under
// assets/. That folder is build output, and is never committed.

import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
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
    // The theme, which a unit test reads whole as text: Vitest gives every
    // stylesheet it does not include as empty.
    css: { include: [/\/src\/theme\.css/] },
  },
})
