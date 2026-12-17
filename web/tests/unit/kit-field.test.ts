// The kit's Field and its parts, as Direction A draws a field: a label
// above, a description in grey, the error in red with its icon and said at
// once; a held field's label grey and never faded; a group, its separator
// in the subtle edge; a set, its legend as a label or as a heading; and a
// caller's class taking the place of the part's own.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSeparator,
  FieldSet,
} from '../../src/components/ui/field'
import * as field from '../../src/components/ui/field'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function draw(render: () => ReturnType<typeof h>) {
  made = await mount(render)
  return (selector: string) => made!.root.querySelector(selector)
}

describe('the kit’s field', () => {
  it('is the eight parts the boards draw, and no other', () => {
    expect(Object.keys(field).sort()).toEqual(['Field', 'FieldDescription', 'FieldError', 'FieldGroup', 'FieldLabel', 'FieldLegend', 'FieldSeparator', 'FieldSet'])
  })

  it('renders a group of a label for its control, a description, the control and its hint, A’s gap apart', async () => {
    const find = await draw(() =>
      h(Field, null, () => [
        h(FieldLabel, { for: 'name' }, () => 'Name'),
        h(FieldDescription, null, () => 'What the agent calls you.'),
        h('input', { id: 'name' }),
      ]),
    )
    const label = find('label') as HTMLLabelElement
    expect({
      role: find('[data-slot=field]')?.getAttribute('role'),
      label: label.textContent,
      labelSlot: label.dataset.slot,
      control: label.control?.id,
      says: find('[data-slot=field-description]')?.textContent,
    }).toEqual({ role: 'group', label: 'Name', labelSlot: 'field-label', control: 'name', says: 'What the agent calls you.' })
    expect(classes(find('[data-slot=field]'))).toEqual(expect.arrayContaining(['flex', 'flex-col', 'gap-1.5']))
    expect(classes(find('[data-slot=field-description]'))).toEqual(expect.arrayContaining(['text-sm', 'text-muted-foreground']))
    expect(classes(find('[data-slot=field]'))).not.toContain('data-[invalid=true]:text-destructive')
  })

  it('says an error at once, in red with its icon, and nothing when there is none', async () => {
    const find = await draw(() => h('div', null, [h(FieldError, null, () => 'Enter a name.'), h('section', null, [h(FieldError, { errors: [] })])]))
    const error = find('[data-slot=field-error]') as HTMLElement
    expect({
      role: error.getAttribute('role'),
      words: error.textContent?.trim(),
      icon: error.querySelector('svg')?.getAttribute('aria-hidden'),
      empty: find('section')?.innerHTML.replace(/<!--.*?-->/g, ''),
    }).toEqual({ role: 'alert', words: 'Enter a name.', icon: 'true', empty: '' })
    expect(classes(error)).toEqual(expect.arrayContaining(['text-destructive', 'font-medium', 'flex', 'gap-1.5']))
  })

  it('lists several errors once each', async () => {
    const find = await draw(() => h(FieldError, { errors: ['Enter a name.', { message: 'Enter a name.' }, 'Use letters.'] }))
    expect([...(find('[data-slot=field-error] ul')?.querySelectorAll('li') ?? [])].map((item) => item.textContent?.trim())).toEqual(['Enter a name.', 'Use letters.'])
  })

  it('held, draws its label grey and never faded', async () => {
    const find = await draw(() => h(Field, { 'data-disabled': 'true' }, () => [h(FieldLabel, { for: 'name' }, () => 'Name'), h('input', { id: 'name', disabled: true })]))
    expect(classes(find('label'))).toContain('group-data-[disabled=true]/field:text-muted-foreground')
    expect([find('[data-slot=field]'), find('label')].flatMap(classes).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('groups fields, a separator between them in the subtle edge', async () => {
    const find = await draw(() => h(FieldGroup, null, () => [h(Field, null, () => 'One'), h(FieldSeparator), h(Field, null, () => 'Two')]))
    expect({
      fields: made!.root.querySelectorAll('[data-slot=field-group] > [data-slot=field]').length,
      separator: find('[data-slot=field-separator] [data-slot=separator]')?.getAttribute('data-orientation'),
    }).toEqual({ fields: 2, separator: 'horizontal' })
    expect(classes(find('[data-slot=field-group]'))).toContain('gap-4')
    expect(classes(find('[data-slot=separator]'))).toContain('bg-border-subtle')
  })

  it('sets fields under a legend, as a label or as a heading', async () => {
    const find = await draw(() =>
      h('div', null, [
        h(FieldSet, { id: 'kind' }, () => [h(FieldLegend, { variant: 'label' }, () => 'Type'), h('input')]),
        h(FieldSet, { id: 'parts' }, () => [h(FieldLegend, null, () => 'Components'), h('input')]),
      ]),
    )
    const legend = (set: string) => find(`#${set} legend`) as HTMLElement
    expect({ tag: find('#kind')?.tagName, label: legend('kind').dataset.variant, heading: legend('parts').dataset.variant }).toEqual({ tag: 'FIELDSET', label: 'label', heading: 'legend' })
    expect(classes(find('#kind'))).toEqual(expect.arrayContaining(['min-w-0', 'gap-4']))
    expect(classes(legend('kind'))).toEqual(expect.arrayContaining(['data-[variant=label]:text-label', 'data-[variant=label]:mb-1.5', 'data-[variant=legend]:font-semibold']))
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const find = await draw(() => h(Field, { class: 'gap-3' }, () => h(FieldDescription, { class: 'text-xs' }, () => 'Last used: opus')))
    expect(classes(find('[data-slot=field]'))).toContain('gap-3')
    expect(classes(find('[data-slot=field]'))).not.toContain('gap-1.5')
    expect(classes(find('[data-slot=field-description]'))).toContain('text-xs')
    expect(classes(find('[data-slot=field-description]'))).not.toContain('text-sm')
  })
})
