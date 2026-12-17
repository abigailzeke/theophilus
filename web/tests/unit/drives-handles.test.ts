// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The drives find the App's parts by their handles alone: a selector that
// names a class matches nothing once a slice restyles the part, and a check
// built on it passes with nothing to check.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const E2E = path.resolve(__dirname, '../../e2e')
const NOT_DRIVES = new Set(['drive.mjs', 'stub.mjs', 'chrome.mjs', 'python.mjs', 'behind.mjs', 'log-entries.mjs'])

// A class in a selector: a dot after the start, a space, a comma, a
// combinator or a bracket, before a name. A file's name, a path or an
// address is not one.
const CLASS = /(?:^|[\s,>+~(])\.[a-z][\w-]*/
const NOT_A_SELECTOR = /^\.{0,2}\/|\.[\w-]+\/|\.(?:mjs|json|png|js|css|html|py|svg|ico|jpg|webmanifest|log|txt)\b|https?:/

describe('the drives', () => {
  it('select no part of the App by a class', () => {
    const found = readdirSync(E2E)
      .filter((name) => name.endsWith('.mjs') && !name.startsWith('look') && !NOT_DRIVES.has(name))
      .flatMap((name) =>
        readFileSync(path.join(E2E, name), 'utf8')
          .split('\n')
          .flatMap((line, index) =>
            [...line.matchAll(/'([^']*)'|"([^"]*)"|`([^`]*)`/g)]
              .map((match) => match[1] ?? match[2] ?? match[3])
              .filter((text) => CLASS.test(text) && !NOT_A_SELECTOR.test(text))
              .map((text) => `${name}:${index + 1} ${text}`),
          ),
      )
    expect(found).toEqual([])
  })
})
