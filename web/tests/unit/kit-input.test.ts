// The kit's Input, as Direction A draws a field: 48 points tall and never
// under the target, on the surface with the control's edge; in error, a
// doubled red edge; held, dashed with grey words and never faded; and a
// caller's class taking the place of the part's own.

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
  it('renders a named text field, as tall as A’s field, on the surface with the control’s edge', async () => {
    const { field } = await input({ placeholder: 'recipes' })
    expect({ name: field.getAttribute('aria-label'), placeholder: field.placeholder, slot: field.dataset.slot }).toEqual({ name: 'Name', placeholder: 'recipes', slot: 'input' })
    expect(classes(field)).toEqual(expect.arrayContaining(['h-field', 'min-h-target', 'rounded-field', 'border', 'border-input', 'bg-card', 'px-4', 'placeholder:text-muted-foreground']))
    expect(classes(field)).not.toContain('bg-input/30')
  })

  it('takes the words typed', async () => {
    const { value, field } = await input()
    field.value = 'recipes'
    field.dispatchEvent(new Event('input'))
    await settle()
    expect(value.value).toBe('recipes')
  })

  it('in error, says so and doubles its red edge', async () => {
    const { field } = await input({ 'aria-invalid': 'true' })
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(classes(field)).toEqual(expect.arrayContaining(['aria-invalid:border-destructive', 'aria-invalid:ring-1', 'aria-invalid:ring-destructive']))
  })

  it('held, is disabled and drawn dashed with grey words, never faded', async () => {
    const { field } = await input({ disabled: true })
    expect(field.disabled).toBe(true)
    expect(classes(field)).toEqual(expect.arrayContaining(['disabled:border-dashed', 'disabled:bg-transparent', 'disabled:text-muted-foreground']))
    expect(classes(field).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('shows the theme’s focus ring, with no ring or outline of its own', async () => {
    const { field } = await input()
    expect(classes(field).filter((name) => name.startsWith('focus-visible:') || name.startsWith('outline'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const { field } = await input({ class: 'font-mono h-target' })
    expect(classes(field)).toEqual(expect.arrayContaining(['font-mono', 'h-target']))
    expect(classes(field)).not.toContain('h-field')
  })
})
