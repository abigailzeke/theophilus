// The kit's Input, as jsdom sees it: a named text field that takes words,
// with the classes of A's field, of a field in error and of a held one.
// How it looks, its 16 points among it, is e2e/kit.mjs's to hold.

import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Input } from '../../src/components/ui/input'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function input(props: Record<string, unknown> = {}) {
  const value = ref<string | number>('')
  made = await mount(() => h(Input, { 'aria-label': 'Name', ...props, modelValue: value.value, 'onUpdate:modelValue': (next: string | number) => (value.value = next) }))
  return { value, field: made.root.querySelector('input') as HTMLInputElement }
}

describe('the kit’s input', () => {
  it('renders a named text field, with the classes of A’s field: its height, its edge, the surface and the field’s text', async () => {
    const { field } = await input({ placeholder: 'recipes' })
    expect({ name: field.getAttribute('aria-label'), placeholder: field.placeholder, slot: field.dataset.slot }).toEqual({ name: 'Name', placeholder: 'recipes', slot: 'input' })
    expect(classes(field)).toEqual(expect.arrayContaining(['h-field', 'min-h-target', 'rounded-field', 'border', 'border-input', 'bg-card', 'px-4', 'text-field', 'placeholder:text-muted-foreground']))
    expect(classes(field)).not.toContain('bg-input/30')
  })

  it('takes the words typed', async () => {
    const { value, field } = await input()
    field.value = 'recipes'
    field.dispatchEvent(new Event('input'))
    await settle()
    expect(value.value).toBe('recipes')
  })

  it('passes the words typed up in the task of the typing, and with no model keeps its own words through a redraw', async () => {
    const { value, field } = await input()
    field.value = 'Typed'
    field.dispatchEvent(new Event('input'))
    const atOnce = value.value
    made?.unmount()
    // A redraw puts the field's model back into it: its name changes, so
    // that the part is drawn again after the typing.
    const name = ref('Name')
    made = await mount(() => h(Input, { 'aria-label': name.value, 'defaultValue': 'Own' }))
    const own = made.root.querySelector('input') as HTMLInputElement
    const atRest = own.value
    own.value = 'Own words'
    own.dispatchEvent(new Event('input'))
    name.value = 'Renamed'
    await settle()
    expect({ atOnce, atRest, redrawn: [own.getAttribute('aria-label'), own.value] }).toEqual({ atOnce: 'Typed', atRest: 'Own', redrawn: ['Renamed', 'Own words'] })
  })

  it('in error, says so, and carries the classes of the doubled red edge', async () => {
    const { field } = await input({ 'aria-invalid': 'true' })
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(classes(field)).toEqual(expect.arrayContaining(['aria-invalid:border-destructive', 'aria-invalid:ring-1', 'aria-invalid:ring-destructive']))
  })

  it('held, is disabled, and carries the held classes and no opacity class', async () => {
    const { field } = await input({ disabled: true })
    expect(field.disabled).toBe(true)
    expect(classes(field)).toEqual(expect.arrayContaining(['disabled:border-dashed', 'disabled:bg-transparent', 'disabled:text-muted-foreground']))
    expect(classes(field).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('carries no focus ring or outline class of its own, so that the theme’s ring is the one shown', async () => {
    const { field } = await input()
    expect(classes(field).filter((name) => name.startsWith('focus-visible:') || name.startsWith('outline'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind, and keeps the field’s text beside a caller’s colour', async () => {
    const { field } = await input({ class: 'font-mono h-target text-destructive' })
    expect(classes(field)).toEqual(expect.arrayContaining(['font-mono', 'h-target', 'text-destructive', 'text-field']))
    expect(classes(field)).not.toContain('h-field')
  })
})
