// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's list of states: each scene on each device in each theme,
// each named once, so that a capture's look.json can list them and the
// compare can tell one from another.

import { describe, expect, it } from 'vitest'
import { DEVICES, STATES, THEMES } from '../../e2e/look-states.mjs'

describe('the states', () => {
  const names = STATES.map((state) => state.name)
  const scenes = [...new Set(names.map((name) => name.split('.')[0]))]

  it('are each named once, as scene.device.theme', () => {
    expect(new Set(names).size).toBe(names.length)
    for (const name of names) expect(name).toMatch(/^[a-z][a-z-]*\.(phone|desktop)\.(light|dark)$/)
  })

  it('hold every scene on every device in every theme, each with its way there', () => {
    expect(STATES).toHaveLength(scenes.length * Object.keys(DEVICES).length * THEMES.length)
    for (const state of STATES) expect(typeof state.reach).toBe('function')
  })

  // The form's own checks refuse what was typed: no server refused it.
  it('name the add-connection form’s own checks as invalid, not refused', () => {
    expect(scenes).toContain('connections-invalid')
    expect(scenes).not.toContain('connections-refused')
  })
})
