// The kit's Alert, as Direction A draws it: a band with an icon that
// carries its tone, the App's words in the text's own colour, and an
// action at its end; announced only as its caller says.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Alert, AlertAction, AlertDescription, AlertTitle } from '../../src/components/ui/alert'

type Given = InstanceType<typeof Alert>['$props']

function drawn(props: Given, action = false) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({
    render: () =>
      h(Alert, props, () => [
        h('svg', { 'data-icon': '' }),
        h(AlertTitle, null, () => 'Title'),
        h(AlertDescription, null, () => [h('p', 'The server is not answering.')]),
        action ? h(AlertAction, null, () => h('button', 'Retry')) : null,
      ]),
  })
  app.mount(root)
  const part = (slot: string) => root.querySelector(`[data-slot=${slot}]`) as HTMLElement | null
  const alert = part('alert')!
  const seen = {
    role: alert.getAttribute('role'),
    classes: alert.className.split(/\s+/),
    title: part('alert-title')!.className.split(/\s+/),
    description: part('alert-description')!.className.split(/\s+/),
    action: part('alert-action')?.className.split(/\s+/) ?? null,
  }
  app.unmount()
  return seen
}

describe('the alert', () => {
  it('carries the role its caller gives: alert, status or note', () => {
    expect(drawn({ role: 'alert' }).role).toBe('alert')
    expect(drawn({ role: 'status' }).role).toBe('status')
    expect(drawn({ variant: 'quiet', role: 'note' }).role).toBe('note')
  })

  it('cannot be drawn without a role, by the type check', () => {
    // @ts-expect-error: a band always says what it is.
    const props: Given = { variant: 'warning' }
    expect(props).toEqual({ variant: 'warning' })
  })

  it('draws a band of a’s least target: the icon, the words beside it and the action at its end', () => {
    const seen = drawn({ role: 'alert' }, true)
    expect(seen.classes).toEqual(
      expect.arrayContaining(['grid', 'grid-cols-[auto_minmax(0,1fr)_auto]', 'min-h-target', 'rounded-md', 'border', 'p-2', 'pl-3.5', 'text-sm', 'text-foreground', '*:[svg]:mt-1.5', 'has-data-[slot=alert-action]:*:[svg]:mt-3.5', 'bg-card']),
    )
    expect(seen.title).toEqual(expect.arrayContaining(['col-start-2', 'font-semibold', 'font-heading']))
    expect(seen.description).toEqual(expect.arrayContaining(['col-start-2', 'py-1', 'group-has-data-[slot=alert-action]/alert:py-3', 'wrap-anywhere']))
    // The words are the text's own colour, never the kit's grey.
    expect(seen.description).not.toContain('text-muted-foreground')
    expect(seen.action).toEqual(expect.arrayContaining(['col-start-3', 'row-span-2', 'row-start-1']))
    expect(seen.action).not.toContain('absolute')
  })

  it('draws the bands the boards draw: soft red with dark words, amber, and quiet', () => {
    const red = drawn({ variant: 'destructive', role: 'alert' }).classes
    expect(red).toEqual(expect.arrayContaining(['bg-destructive-subtle', 'border-transparent', '*:[svg]:text-destructive', 'text-foreground']))
    expect(red).not.toContain('text-destructive')
    expect(red).not.toContain('*:[svg]:text-muted-foreground')
    const amber = drawn({ variant: 'warning', role: 'status' }).classes
    expect(amber).toEqual(expect.arrayContaining(['bg-warning-subtle', 'border-transparent', '*:[svg]:text-warning']))
    const quiet = drawn({ variant: 'quiet', role: 'note' }).classes
    expect(quiet).toEqual(expect.arrayContaining(['bg-sunken', 'border-border-subtle', '*:[svg]:text-muted-foreground']))
    expect(quiet).not.toContain('bg-card')
  })

  it('lets a caller’s class win over the part’s own', () => {
    const seen = drawn({ variant: 'warning', role: 'status', class: 'rounded-notice bg-card p-3' })
    expect(seen.classes).toEqual(expect.arrayContaining(['rounded-notice', 'bg-card', 'p-3']))
    expect(seen.classes).not.toContain('rounded-md')
    expect(seen.classes).not.toContain('bg-warning-subtle')
    expect(seen.classes).not.toContain('p-2')
    expect(seen.classes).not.toContain('pl-3.5')
  })
})
