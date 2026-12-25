// Where the pictures of every drive go: the folder that E2E_SHOTS names, or
// e2e/shots. It is there once this module is loaded.

import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const SHOTS = path.resolve(process.env.E2E_SHOTS ?? fileURLToPath(new URL('./shots', import.meta.url)))
await mkdir(SHOTS, { recursive: true })
