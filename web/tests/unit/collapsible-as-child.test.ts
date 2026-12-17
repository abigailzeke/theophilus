// The collapsible's trigger given as a child of the caller's: the log's row
// and a connection's tool count each draw their own trigger. Such a child
// keeps the display it names, since the trigger's own inline-flex comes
// later in the build's rules than grid or flex and would win over it.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Collapsible, CollapsibleTrigger } from '../../src/components/ui/collapsible'

function child(own: string) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({
    render: () => h(Collapsible, null, () => h(CollapsibleTrigger, { asChild: true }, () => h('button', { type: 'button', class: own }, 'A row'))),
  })
  app.mount(root)
  const classes = root.querySelector('button')!.className.split(/\s+/)
  app.unmount()
  return classes
}

describe('the collapsible’s trigger given as a child', () => {
  it('gives a child that lays itself out as a grid no inline-flex of its own', () => {
    const classes = child('grid grid-cols-[minmax(0,1fr)_auto] w-full')
    expect(classes).toContain('grid')
    expect(classes).not.toContain('inline-flex')
  })
})
