// The page beneath a phone's status area. Opened from an iPhone's home
// screen it is drawn up to the screen's own edge, behind the clock, and down
// to the screen's foot, and the top's ground fades from that edge. What is
// seen there is e2e/under-the-top.mjs's to hold, and what iOS makes of the
// style and of the root's height a phone's alone to show.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import PAGE from '../../index.html?raw'
import { ScrollEdge } from '../../src/components/ui/scroll-edge'
import THEME_CSS from '../../src/theme.css?raw'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

const page = new DOMParser().parseFromString(PAGE, 'text/html')
const meta = (name: string) => page.querySelector(`meta[name="${name}"]`)?.getAttribute('content')

describe('the page from the home screen', () => {
  it('is drawn beneath the status area', () => {
    expect(meta('viewport')).toContain('viewport-fit=cover')
    expect(meta('apple-mobile-web-app-status-bar-style')).toBe('black-translucent')
  })

  it('has a root as tall as the screen there, and nowhere else', () => {
    expect(THEME_CSS.replace(/\s+/g, ' ')).toContain('@media (display-mode: standalone) { html { min-height: 100lvh; } }')
    expect(THEME_CSS.match(/100lvh/g)).toHaveLength(1)
  })
})

describe('the ground of the top', () => {
  it('fades from its own upper edge, over the status area too', async () => {
    made = await mount(() => [h(ScrollEdge)])
    const names = classes(made.root.querySelector('[data-slot=scroll-edge]')!)
    expect(names).toContain('from-background')
    expect(names.filter((name) => /^from-\[/.test(name))).toEqual([])
  })
})
