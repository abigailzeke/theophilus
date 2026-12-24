// The kit's Glass, as jsdom sees it: a button in one draws itself as the
// glass variant, whatever its caller asks of it and through a part between
// the two, since the glass is its ground, and nothing of it has a ground of
// its own at rest; and out of one it is as its caller asks. How it looks is
// e2e/kit.mjs's to hold.

import { h, type VNode } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Button } from '../../src/components/ui/button'
import { Glass } from '../../src/components/ui/glass'
import { ShareControl } from '../../src/components/ui/share'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The variant of each button drawn, and whether it or its face has a ground
// at rest.
async function drawn(render: () => VNode[]) {
  made = await mount(render)
  return [...made.root.querySelectorAll<HTMLElement>('[data-slot=button]')].map((button) => [button.dataset.variant, classes(button).some((name) => /^(before:)?bg-(card|primary)$/.test(name))])
}
const asked = () => [h(Button), h(Button, { size: 'round' }), h(Button, { size: 'round', variant: 'outline' }), h(ShareControl, { href: '/kit-share.txt', opens: 'share' })]

describe('the kit’s glass', () => {
  it('is the ground of every button in it, whatever its caller asks, and of one inside another part', async () => {
    expect(await drawn(() => [h(Glass, asked)])).toEqual([['glass', false], ['glass', false], ['glass', false], ['glass', false]])
  })

  it('leaves a button out of it as its caller asks', async () => {
    expect(await drawn(() => [h(Glass), ...asked()])).toEqual([[undefined, true], [undefined, true], ['outline', true], ['outline', true]])
  })
})
