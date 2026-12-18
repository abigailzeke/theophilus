// The kit's NativeSelect, the system's own select, as jsdom sees it: named,
// with its options and its chevron; the option chosen; and the classes of
// A's field, of the small one in a row of filters, of a field in error and
// of a held one, its wrapper's among them. How it looks, its 16 points
// among it, is e2e/kit.mjs's to hold.

import type { AcceptableValue } from 'reka-ui'
import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { NativeSelect, NativeSelectOption } from '../../src/components/ui/native-select'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function select(props: Record<string, unknown> = {}) {
  const chosen = ref<AcceptableValue>('opus')
  made = await mount(() =>
    h(NativeSelect, { 'aria-label': 'Model', ...props, modelValue: chosen.value, 'onUpdate:modelValue': (value: AcceptableValue) => (chosen.value = value) }, () =>
      ['sonnet', 'opus', 'haiku'].map((choice) => h(NativeSelectOption, { key: choice, value: choice }, () => choice)),
    ),
  )
  const wrapper = made.root.querySelector('[data-slot=native-select-wrapper]') as HTMLElement
  const field = made.root.querySelector('select') as HTMLSelectElement
  return { chosen, wrapper, field }
}

describe('the kit’s system select', () => {
  it('renders the system’s own select, named, with its options and a chevron, with the classes of A’s field', async () => {
    const { wrapper, field } = await select()
    expect({
      name: field.getAttribute('aria-label'),
      value: field.value,
      options: [...field.options].map((option) => option.value),
      icon: wrapper.querySelector('[data-slot=native-select-icon]')?.getAttribute('aria-hidden'),
      size: field.dataset.size,
    }).toEqual({ name: 'Model', value: 'opus', options: ['sonnet', 'opus', 'haiku'], icon: 'true', size: 'default' })
    expect(classes(field)).toEqual(expect.arrayContaining(['h-field', 'min-h-target', 'rounded-field', 'border-input', 'bg-card', 'appearance-none', 'text-field']))
    expect(classes(field.options[0])).toEqual(expect.arrayContaining(['bg-card', 'text-card-foreground']))
    expect(classes(wrapper)).toEqual(expect.arrayContaining(['relative', 'w-full']))
  })

  it('takes the option chosen', async () => {
    const { chosen, field } = await select()
    field.value = 'haiku'
    field.dispatchEvent(new Event('change'))
    await settle()
    expect(chosen.value).toBe('haiku')
  })

  it('shows the value it is given once drawn again, and not a choice its owner did not take', async () => {
    const said = ref('')
    made = await mount(() =>
      h(NativeSelect, { 'aria-label': 'Model', 'aria-describedby': said.value || undefined, modelValue: 'opus' }, () =>
        ['sonnet', 'opus', 'haiku'].map((choice) => h(NativeSelectOption, { key: choice, value: choice }, () => choice)),
      ),
    )
    const field = made.root.querySelector('select') as HTMLSelectElement
    field.value = 'haiku'
    field.dispatchEvent(new Event('change'))
    await settle()
    said.value = 'why'
    await settle()
    expect([field.value, field.getAttribute('aria-describedby')]).toEqual(['opus', 'why'])
  })

  it('given no value, is the system’s plain select: its first option at rest, and a choice kept once drawn again, and said', async () => {
    const said = ref('')
    const heard: AcceptableValue[] = []
    made = await mount(() =>
      h(NativeSelect, { 'aria-label': 'Model', 'aria-describedby': said.value || undefined, 'onUpdate:modelValue': (value: AcceptableValue) => heard.push(value) }, () =>
        ['sonnet', 'opus', 'haiku'].map((choice) => h(NativeSelectOption, { key: choice, value: choice }, () => choice)),
      ),
    )
    const field = made.root.querySelector('select') as HTMLSelectElement
    const atRest = field.value
    field.value = 'haiku'
    field.dispatchEvent(new Event('change'))
    await settle()
    said.value = 'why'
    await settle()
    expect([atRest, field.value, heard]).toEqual(['sonnet', 'haiku', ['haiku']])
  })

  it('is marked small, and carries the target’s height, in a row of filters', async () => {
    const { field } = await select({ size: 'sm' })
    expect(field.dataset.size).toBe('sm')
    expect(classes(field)).toContain('data-[size=sm]:h-target')
  })

  it('in error, says so, and carries the classes of the doubled red edge', async () => {
    const { field } = await select({ 'aria-invalid': 'true' })
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(classes(field)).toEqual(expect.arrayContaining(['aria-invalid:border-destructive', 'aria-invalid:ring-1', 'aria-invalid:ring-destructive']))
  })

  it('held, is disabled, and carries the held classes, with no opacity class on it or its wrapper', async () => {
    const { wrapper, field } = await select({ disabled: true })
    expect(field.disabled).toBe(true)
    expect(classes(field)).toEqual(expect.arrayContaining(['disabled:border-dashed', 'disabled:bg-transparent', 'disabled:text-muted-foreground']))
    expect([wrapper, field].flatMap(classes).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('takes a caller’s class on its wrapper in place of its own of the same kind', async () => {
    const { wrapper } = await select({ class: 'w-40' })
    expect(classes(wrapper)).toContain('w-40')
    expect(classes(wrapper)).not.toContain('w-full')
  })
})
