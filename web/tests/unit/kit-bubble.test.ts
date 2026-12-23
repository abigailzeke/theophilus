// The kit's Bubble, as jsdom sees it: a button in one that holds a control
// draws itself as a ghost, whatever its caller asks of it and through a
// part between the two, since the bubble's face is its ground; and out of
// one, and in one that holds words, it is as its caller asks. How it looks
// is e2e/kit.mjs's to hold.

import { h, type VNode } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Bubble } from '../../src/components/ui/bubble'
import { Button } from '../../src/components/ui/button'
import { ShareControl } from '../../src/components/ui/share'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The variant of each button drawn, and whether its face has a ground.
async function drawn(render: () => VNode[]) {
  made = await mount(render)
  return [...made.root.querySelectorAll<HTMLElement>('[data-slot=button]')].map((button) => [button.dataset.variant, classes(button).some((name) => /^before:bg-(card|primary)$/.test(name))])
}
const asked = () => [h(Button, { size: 'round' }), h(Button, { size: 'round', variant: 'outline' }), h(ShareControl, { href: '/kit-share.txt', opens: 'share' })]

describe('the kit’s bubble', () => {
  it('that holds a control makes a ghost of it, whatever its caller asks, and of one inside another part', async () => {
    expect(await drawn(() => asked().map((control) => h(Bubble, { holds: 'control' }, () => control)))).toEqual([['ghost', false], ['ghost', false], ['ghost', false]])
  })

  it('that holds words leaves a button as its caller asks, as no bubble does', async () => {
    const plain = [[undefined, true], ['outline', true], ['outline', true]]
    expect(await drawn(() => [h(Bubble, { holds: 'words' }, asked)])).toEqual(plain)
    made?.unmount()
    expect(await drawn(asked)).toEqual(plain)
  })
})
