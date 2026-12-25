// @ts-nocheck: the drives' own module, which the App's types do not cover.
// @vitest-environment node

import { afterEach, describe, expect, it, vi } from 'vitest'
import { askedOfGlass, inSanFrancisco } from '../../e2e/unasked.mjs'

afterEach(() => vi.restoreAllMocks())

const printed = () => vi.spyOn(console, 'log').mockImplementation(() => {}).mock.calls

// A page as the module asks it, and its browser, by what each says.
function pageOf({ compositing = 'enabled', scale = 1, dark = false, faces = [] }) {
  const said = {
    'SystemInfo.getInfo': { gpu: { featureStatus: { gpu_compositing: compositing } } },
    'DOM.getDocument': { root: { nodeId: 1 } },
    'DOM.querySelector': { nodeId: 2 },
    'CSS.getPlatformFontsForNode': { fonts: faces.map((familyName) => ({ familyName })) },
  }
  const createCDPSession = async () => ({ send: async (method) => said[method], detach: async () => {} })
  return { evaluate: async () => ({ scale, dark }), createCDPSession, browser: () => ({ target: () => ({ createCDPSession }) }) }
}

describe('a check of a glass', () => {
  const RING = 'the ground inside a ring'
  const LETTERS = 'the letters beneath an edge'
  const SHADOW = 'the shadow at an edge'
  const isAsked = async (what, page) => {
    const lines = printed()
    const record = vi.fn()
    const check = await askedOfGlass(pageOf(page), what, record)
    check('the glass', false, 'as it is drawn')
    if (record.mock.calls.length) expect(record.mock.calls).toEqual([['the glass', false, 'as it is drawn']])
    else expect(lines.flat()).toEqual([expect.stringMatching(/^skipped: the glass: Chrome draws without a GPU here, which .+/)])
    return record.mock.calls.length === 1
  }

  it.each([RING, LETTERS, SHADOW])('of %s is recorded where Chrome has a GPU, on every page', async (what) => {
    for (const scale of [1, 2, 3]) for (const dark of [false, true]) expect(await isAsked(what, { scale, dark })).toBe(true)
  })

  it.each([
    [RING, { scale: 1, dark: false }, false],
    [RING, { scale: 2, dark: true }, false],
    [LETTERS, { scale: 1, dark: false }, true],
    [LETTERS, { scale: 2, dark: false }, false],
    [LETTERS, { scale: 3, dark: true }, false],
    [SHADOW, { scale: 1, dark: false }, false],
    [SHADOW, { scale: 1, dark: true }, true],
    [SHADOW, { scale: 2, dark: false }, true],
  ])('of %s, where it has none, on a page %o: recorded, %s', async (what, page, asked) => {
    expect(await isAsked(what, { ...page, compositing: 'disabled_software' })).toBe(asked)
  })
})

describe('the widths of San Francisco', () => {
  it('are asked where the words are drawn in it', async () => {
    const lines = printed()
    expect(await inSanFrancisco(pageOf({ faces: ['.SF NS'] }), '#line', 'the widths')).toBe(true)
    expect(lines).toEqual([])
  })

  it('are not taken for asked where no words are found', async () => {
    await expect(inSanFrancisco(pageOf({ faces: [] }), '#line', 'the widths')).rejects.toThrow('no words are drawn in #line')
  })

  it('are skipped in another typeface, which the line names', async () => {
    const lines = printed()
    expect(await inSanFrancisco(pageOf({ faces: ['Ubuntu Sans'] }), '#line', 'the widths')).toBe(false)
    expect(lines.flat()).toEqual([expect.stringMatching(/^skipped: the widths: .*San Francisco.*Ubuntu Sans here$/)])
  })
})
