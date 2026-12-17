// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The App's own handles against shadcn-vue's parts. The kit's styles and
// its parts' own classes select by `data-slot` (`has-[>[data-slot=...]]`,
// `*:data-[slot=...]` and the like), so an element of the App's that
// carries a name one of the kit's parts uses is styled as that part, and a
// test that finds the App's element by it finds the kit's part too once a
// slice draws one.

import { readdirSync, readFileSync, statSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = path.resolve(__dirname, '../../src')
const KIT = path.join(SRC, 'components', 'ui')

// The slots of the kit's parts the plan draws, as shadcn-vue's registry
// names them.
const KIT_SLOTS = new Set([
  'alert', 'alert-title', 'alert-description',
  'badge',
  'button', 'button-group',
  'card', 'card-header', 'card-title', 'card-description', 'card-action', 'card-content', 'card-footer',
  'checkbox', 'checkbox-indicator',
  'collapsible', 'collapsible-trigger', 'collapsible-content',
  'dialog', 'dialog-trigger', 'dialog-portal', 'dialog-close', 'dialog-overlay', 'dialog-content', 'dialog-header', 'dialog-footer', 'dialog-title', 'dialog-description',
  'empty', 'empty-header', 'empty-media', 'empty-title', 'empty-description', 'empty-content',
  'field', 'field-set', 'field-legend', 'field-group', 'field-content', 'field-label', 'field-title', 'field-description', 'field-separator', 'field-error',
  'input', 'textarea', 'label', 'separator', 'skeleton', 'spinner', 'kbd',
  'item', 'item-group', 'item-separator', 'item-media', 'item-content', 'item-title', 'item-description', 'item-actions', 'item-header', 'item-footer',
  'progress', 'progress-indicator',
  'radio-group', 'radio-group-item', 'radio-group-indicator',
  'select', 'select-trigger', 'select-value', 'select-content', 'select-item', 'select-label', 'select-group', 'select-separator',
  'sheet', 'sheet-trigger', 'sheet-close', 'sheet-overlay', 'sheet-content', 'sheet-header', 'sheet-footer', 'sheet-title', 'sheet-description',
  'switch', 'switch-thumb',
  'tooltip', 'tooltip-trigger', 'tooltip-content',
])

function sources(folder: string): string[] {
  return readdirSync(folder).flatMap((name) => {
    const at = path.join(folder, name)
    if (at === KIT) return []
    if (statSync(at).isDirectory()) return sources(at)
    return /\.(vue|ts)$/.test(name) ? [at] : []
  })
}

// Every data-slot the App's own source writes, with the file it is in.
function appSlots(): [string, string][] {
  return sources(SRC).flatMap((file) =>
    [...readFileSync(file, 'utf8').matchAll(/data-slot(?:="|': ')([a-z0-9-]+)/g)].map(([, name]) => [name, path.relative(SRC, file)] as [string, string]),
  )
}

describe('the App’s handles', () => {
  it('use no name of one of the kit’s parts', () => {
    const taken = [...new Set(appSlots().filter(([name]) => KIT_SLOTS.has(name)).map(([name, file]) => `${name} in ${file}`))]
    expect(taken).toEqual([])
  })
})
