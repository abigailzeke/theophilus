// The kit's NativeSelect, the system's own select in A's field: 48 points
// tall, or the target's in a row of filters, with its chevron; in error, a
// doubled red edge; held, dashed with grey words, its wrapper never faded;
// and a caller's class taking the place of the part's own.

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
  it('renders the system’s own select, named, with its options and a chevron, in A’s field', async () => {
    const { wrapper, field } = await select()
    expect({
      name: field.getAttribute('aria-label'),
      value: field.value,
      options: [...field.options].map((option) => option.value),
      icon: wrapper.querySelector('[data-slot=native-select-icon]')?.getAttribute('aria-hidden'),
      size: field.dataset.size,
    }).toEqual({ name: 'Model', value: 'opus', options: ['sonnet', 'opus', 'haiku'], icon: 'true', size: 'default' })
    expect(classes(field)).toEqual(expect.arrayContaining(['h-field', 'min-h-target', 'rounded-field', 'border-input', 'bg-card', 'appearance-none']))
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

  it('stands at the target’s height, small, in a row of filters', async () => {
    const { field } = await select({ size: 'sm' })
    expect(field.dataset.size).toBe('sm')
    expect(classes(field)).toContain('data-[size=sm]:h-target')
  })

  it('in error, says so and doubles its red edge', async () => {
    const { field } = await select({ 'aria-invalid': 'true' })
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(classes(field)).toEqual(expect.arrayContaining(['aria-invalid:border-destructive', 'aria-invalid:ring-1', 'aria-invalid:ring-destructive']))
  })

  it('held, is disabled and drawn dashed with grey words, and neither it nor its wrapper is faded', async () => {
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
