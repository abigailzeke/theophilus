// The kit's ShareControl, as jsdom sees it: a link to a file's bytes that
// opens them in a new tab, with no opener and no referrer, of the kit's
// outline Button, of its size `round` by default, or `default` with its
// words; its mark the share mark where it shares and the new tab's where it
// opens one, hidden from a screen reader, and its name its caller's. Not
// ready, it is held by aria-disabled and busy, shows the kit's spinner in
// its mark's place, and takes no press. How it looks is e2e/kit.mjs's to
// hold.

import { ExternalLinkIcon, ShareIcon } from '@lucide/vue'
import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { ShareControl } from '../../src/components/ui/share'
import { mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The paths of a mark, as Lucide draws it.
async function markOf(icon: typeof ShareIcon) {
  const drawn = await mount(() => h(icon))
  const paths = drawn.root.querySelector('svg')!.innerHTML
  drawn.unmount()
  return paths
}

async function seen(opens: 'share' | 'tab', { size, words, ready, pressed }: { size?: 'round' | 'default'; words?: string; ready?: boolean; pressed?: () => void } = {}) {
  made?.unmount()
  made = await mount(() => h(ShareControl, { href: '/api/files/a1b2c3d4e5f60718', opens, size, ready, onClick: pressed, 'aria-label': words ? undefined : 'Share plan.md' }, words ? () => words : undefined))
  const link = made.root.firstElementChild as HTMLElement
  return {
    link,
    tag: link.localName,
    attributes: ['href', 'target', 'rel', 'aria-label'].map((name) => link.getAttribute(name)),
    kit: [link.dataset.slot, link.dataset.variant, link.dataset.size],
    held: [link.getAttribute('aria-disabled'), link.getAttribute('aria-busy')],
    mark: link.querySelector('svg')!.innerHTML,
    spinner: link.querySelector('[data-slot=spinner]') !== null,
    hidden: link.querySelector('svg')!.getAttribute('aria-hidden'),
    words: link.textContent?.trim(),
  }
}

describe('the kit’s share control', () => {
  it('is a link to the bytes in a new tab, with no opener and no referrer, of the size round, named by its caller, its mark the share mark where it shares', async () => {
    const share = await markOf(ShareIcon)
    const { link: _link, ...found } = await seen('share')
    expect(found).toEqual({
      tag: 'a',
      attributes: ['/api/files/a1b2c3d4e5f60718', '_blank', 'noopener noreferrer', 'Share plan.md'],
      kit: ['button', 'outline', 'round'],
      held: [null, null],
      mark: share,
      spinner: false,
      hidden: 'true',
      words: '',
    })
  })

  it('takes the new tab’s mark where it opens one, and is of the size default with its words where it is given them', async () => {
    const tab = await markOf(ExternalLinkIcon)
    const opened = await seen('tab', { size: 'default', words: 'Open in a new tab' })
    expect([opened.mark === tab, opened.kit, opened.words, opened.attributes[3]]).toEqual([true, ['button', 'outline', 'default'], 'Open in a new tab', null])
  })

  it('not ready, is held by aria-disabled and busy, shows the kit’s spinner in its mark’s place, and takes no press', async () => {
    let presses = 0
    const found = await seen('share', { size: 'default', words: 'Share', ready: false, pressed: () => (presses += 1) })
    const press = new MouseEvent('click', { bubbles: true, cancelable: true })
    found.link.dispatchEvent(press)
    expect({ held: found.held, spinner: found.spinner, marks: found.link.querySelectorAll('svg').length, presses, stopped: press.defaultPrevented }).toEqual({
      held: ['true', 'true'],
      spinner: true,
      marks: 1,
      presses: 0,
      stopped: true,
    })
  })
})
