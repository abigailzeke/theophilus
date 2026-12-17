// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's capture, on its command line, where it refuses before
// Chrome starts.

import { access, mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { afterAll, describe, expect, it } from 'vitest'
import { look } from './look-helpers'

const folders = []
afterAll(() => Promise.all(folders.map((folder) => rm(folder, { recursive: true, force: true }))))

describe('a capture', () => {
  it('whose --only matches no state is refused before Chrome starts, and writes nothing', async () => {
    const parent = await mkdtemp(path.join(tmpdir(), 'look-capture-'))
    folders.push(parent)
    const out = path.join(parent, 'misspelt')
    const result = look('capture', out, '--only', 'conversaton')
    expect(result.code).toBe(2)
    expect(result.stderr).toBe('--only conversaton matches no state, so there is nothing to capture\n')
    await expect(access(out)).rejects.toThrow()
  })
})
