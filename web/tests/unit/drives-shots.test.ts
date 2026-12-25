// @ts-nocheck: the drives' own modules, which the App's types do not cover.
// @vitest-environment node
//
// Where the pictures of a drive go: one module says it for every drive, so
// that whoever runs one finds its pictures by the one name.

import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'

const E2E = path.resolve(__dirname, '../../e2e')

afterEach(() => vi.unstubAllEnvs())

describe('the pictures of the drives', () => {
  it('go to the folder that E2E_SHOTS names, which is made', async () => {
    const folder = mkdtempSync(path.join(tmpdir(), 'theophilus-shots-'))
    try {
      vi.stubEnv('E2E_SHOTS', path.join(folder, 'of/a/drive'))
      expect((await import('../../e2e/shots.mjs')).SHOTS).toBe(path.join(folder, 'of/a/drive'))
      expect(existsSync(path.join(folder, 'of/a/drive'))).toBe(true)
    } finally {
      rmSync(folder, { recursive: true })
    }
  })

  it('go where no other file of the drives says for itself', () => {
    const files = readdirSync(E2E, { recursive: true }).filter((file) => file.endsWith('.mjs') && file !== 'shots.mjs')
    expect(files.length).toBeGreaterThan(38)
    expect(files.filter((file) => /process\.env\.\w*SHOTS|SHOTS = /.test(readFileSync(path.join(E2E, file), 'utf8')))).toEqual([])
  })
})
