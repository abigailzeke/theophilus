// The kit's ShareControl, as jsdom sees it: a link to a file's bytes that
// opens them in a new tab, with no opener and no referrer, drawn as the
// kit's outline Button, round by default, or the pill with its words; its
// mark the share mark where it shares and the new tab's where it opens one,
// hidden from a screen reader, and its name its caller's. How it looks is
// e2e/kit.mjs's to hold.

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

async function seen(opens: 'share' | 'tab', size?: 'round' | 'default', words?: string) {
  made?.unmount()
  made = await mount(() => h(ShareControl, { href: '/api/files/a1b2c3d4e5f60718', opens, size, 'aria-label': words ? undefined : 'Share plan.md' }, words ? () => words : undefined))
  const link = made.root.firstElementChild as HTMLElement
  return {
    tag: link.localName,
    link: ['href', 'target', 'rel', 'aria-label'].map((name) => link.getAttribute(name)),
    kit: [link.dataset.slot, link.dataset.variant, link.dataset.size],
    mark: link.querySelector('svg')!.innerHTML,
    hidden: link.querySelector('svg')!.getAttribute('aria-hidden'),
    words: link.textContent?.trim(),
  }
}

describe('the kit’s share control', () => {
  it('is a link to the bytes in a new tab, with no opener and no referrer, round and named by its caller, its mark the share mark where it shares', async () => {
    const share = await markOf(ShareIcon)
    expect(await seen('share')).toEqual({
      tag: 'a',
      link: ['/api/files/a1b2c3d4e5f60718', '_blank', 'noopener noreferrer', 'Share plan.md'],
      kit: ['button', 'outline', 'round'],
      mark: share,
      hidden: 'true',
      words: '',
    })
  })

  it('takes the new tab’s mark where it opens one, and is the pill with its words where it is given them', async () => {
    const tab = await markOf(ExternalLinkIcon)
    const opened = await seen('tab', 'default', 'Open in a new tab')
    expect([opened.mark === tab, opened.kit, opened.words, opened.link[3]]).toEqual([true, ['button', 'outline', 'default'], 'Open in a new tab', null])
  })
})
