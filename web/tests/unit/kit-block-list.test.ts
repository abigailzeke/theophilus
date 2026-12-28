// The kit's block of a list as jsdom sees it, which lays nothing out: where its
// words are drawn is a stand-in's (line-boxes.ts). An item with an address is a
// link as wide as its row, whose press and whose pointer coming down are said
// with the item; one that is lost leads nowhere; an icon stands where there is
// no picture, and a sentence of its own under a row; the mark of how an item
// stands keeps its room beside them; a row is known by its item's key, and by its
// place where that tells it from no other; and in a place that tells what of it
// is in the open, a link takes no press while none of its words can be read, and
// is let go of as it leaves. How it looks, and a real press, are held in a
// browser, by e2e/kit/block-list.mjs.

import { FileIcon, FileXIcon } from '@lucide/vue'
import { defineComponent, h, nextTick, provide, shallowRef } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { BlockList, OPEN_PART, type BlockItem, type OpenPart } from '../../src/components/ui/block'
import { classes, mount } from './kit-mount'
import { lineBoxes } from './line-boxes'

let made: Awaited<ReturnType<typeof mount>> | null = null
let boxes: ReturnType<typeof lineBoxes> | null = null
afterEach(() => {
  made?.unmount()
  boxes?.end()
  made = boxes = null
  vi.restoreAllMocks()
})

const leading = (title: string, more: Partial<BlockItem> = {}): BlockItem => ({ title, facts: 'Its facts', href: `/to/${title}`, ...more })

// The list of some items, and what it says; in a place that tells `open` of
// itself, where that is given.
async function drawn(items: BlockItem[], open?: OpenPart | null) {
  made?.unmount()
  const [given, told] = [shallowRef(items), shallowRef<OpenPart | null>(null)]
  const said: unknown[][] = []
  const Place = defineComponent(() => {
    if (open !== undefined) provide(OPEN_PART, told)
    return () => h(BlockList, { items: given.value, onOpen: (event: MouseEvent, item: BlockItem) => (said.push(['open', item, event.type]), event.preventDefault()), onReady: (item: BlockItem) => said.push(['ready', item]) })
  })
  made = await mount(() => h(Place))
  const { root } = made
  const tell = async (next: OpenPart | null) => {
    told.value = next && { ...next }
    await nextTick()
  }
  if (open) await tell(open)
  const rows = () => [...root.querySelectorAll<HTMLElement>('li')]
  return {
    root,
    said,
    tell,
    rows,
    links: () => [...root.querySelectorAll<HTMLAnchorElement>('a')],
    // The words of each row, by the parts it is made of.
    parts: () => rows().map((row) => [...row.querySelector('[data-slot=item-link]')!.children].map((part) => (part as HTMLElement).dataset.slot ?? part.localName)),
    becomes: async (next: BlockItem[]) => {
      given.value = next
      await nextTick()
    },
  }
}

describe('an item of a list', () => {
  it('that has an address is a link in a tab of its own, with an arrow at its end, and one that has none is no control and has none', async () => {
    const { root, links, rows, parts } = await drawn([leading('One'), { title: 'Two', facts: 'Its facts' }])
    expect(links().map((link) => [link.getAttribute('href'), link.target, link.rel, link.textContent!.trim(), link.closest('li') === rows()[0]])).toEqual([['/to/One', '_blank', 'noopener noreferrer', 'OneIts facts', true]])
    expect(parts()).toEqual([['item-content', 'block-arrow'], ['item-content']])
    expect([root.querySelectorAll('button, [tabindex], [role=button]').length, root.querySelector('[data-slot=block-arrow] svg')!.getAttribute('aria-hidden')]).toEqual([0, 'true'])
    // The whole of its row is shaded and ringed, as a question's is.
    expect(classes(links()[0])).toEqual(expect.arrayContaining(['relative', 'after:absolute', 'after:-inset-x-2.5', 'after:inset-y-0.5', 'hover:after:bg-accent', 'active:after:bg-pressed', 'focus-visible:after:outline-ring']))
    expect(classes(rows()[1].querySelector('[data-slot=item-link]')).filter((each) => each.includes('after:'))).toEqual([])
  })

  it('that has an address says a press on it, with the event and itself, whoever is to stop it, and that a pointer came down on it; and one with none says nothing', async () => {
    const items = [leading('One'), { title: 'Two' }]
    const { said, links, rows } = await drawn(items)
    links()[0].dispatchEvent(new Event('pointerdown', { bubbles: true }))
    const press = new MouseEvent('click', { bubbles: true, cancelable: true })
    links()[0].querySelector('bdi')!.dispatchEvent(press)
    for (const type of ['pointerdown', 'click']) rows()[1].querySelector('bdi')!.dispatchEvent(new Event(type, { bubbles: true }))
    expect(said).toEqual([['ready', items[0]], ['open', items[0], 'click']])
    expect(press.defaultPrevented).toBe(true)
  })

  it('that is lost is no link, though it has an address besides: its title in grey, and its icon in a dashed square', async () => {
    const { root, rows, parts } = await drawn([leading('One', { icon: FileIcon }), leading('Two', { icon: FileXIcon, lost: true })])
    expect([root.querySelectorAll('a').length, parts()]).toEqual([1, [['block-icon', 'item-content', 'block-arrow'], ['block-icon', 'item-content']]])
    const [one, two] = rows().map((row) => [classes(row.querySelector('[data-slot=item-title]')).includes('text-muted-foreground'), classes(row.querySelector('[data-slot=block-icon]')).includes('border-dashed')])
    expect([one, two, rows().map((row) => row.dataset.state)]).toEqual([[false, false], [true, true], [undefined, 'lost']])
  })

  it('has its icon, hidden from a screen reader, where it has one and no picture, and its picture alone where it has both', async () => {
    const { rows, parts } = await drawn([{ title: 'One', icon: FileIcon }, { title: 'Two', icon: FileIcon, picture: '/two.png' }, { title: 'Three', picture: '/three.png' }, { title: 'Four' }])
    expect(parts()).toEqual([['block-icon', 'item-content'], ['picture', 'item-content'], ['picture', 'item-content'], ['item-content']])
    expect(rows()[0].querySelector('[data-slot=block-icon]')!.getAttribute('aria-hidden')).toBe('true')
    const sized = (row: number) => classes(rows()[row].querySelector('[data-slot=item-link]')!.firstElementChild).filter((each) => /^(size|rounded)-/.test(each))
    expect(sized(0)).toEqual(sized(1))
  })

  it('has a sentence of its own under its row, announced as it comes, and no part of the link', async () => {
    const { rows, links, becomes } = await drawn([leading('One'), leading('Two')])
    await becomes([leading('One'), leading('Two', { error: 'It could not be done.' })])
    expect(rows().map((row) => row.querySelector('[role=alert]')?.textContent?.trim() ?? null)).toEqual([null, 'It could not be done.'])
    expect(links()[1].textContent).not.toContain('It could not be done.')
  })

  it('keeps the mark of how it stands after what stands for it, and a row with none that mark’s room where another has one', async () => {
    const { parts } = await drawn([leading('One', { icon: FileIcon, tone: 'good' }), leading('Two', { icon: FileIcon }), { title: 'Three' }])
    expect(parts()).toEqual([['block-icon', 'block-tone', 'item-content', 'block-arrow'], ['block-icon', 'span', 'item-content', 'block-arrow'], ['span', 'item-content']])
  })
})

describe('a row of a list', () => {
  const named = () => document.activeElement!.querySelector('bdi')?.textContent ?? null

  it('is known by its item’s key, so that the focus is on the same item as another comes before it, or leaves', async () => {
    const [one, two, three] = ['One', 'Two', 'Three'].map((title) => leading(title, { key: title }))
    const { links, becomes } = await drawn([one, two])
    const row = links()[1]
    row.focus()
    await becomes([three, one, two])
    expect([named(), links()[2] === row]).toEqual(['Two', true])
    await becomes([two])
    expect([named(), links()[0] === row]).toEqual(['Two', true])
  })

  it('is known by its place where its item has no key, and where two have the same, so that none is taken for another', async () => {
    for (const key of [undefined, 'same']) {
      const [one, two, three] = ['One', 'Two', 'Three'].map((title) => leading(title, { key }))
      const { links, becomes } = await drawn([one, two])
      const row = links()[1]
      await becomes([three, one, two])
      expect([key, links().length, links()[1] === row]).toEqual([key, 3, true])
    }
    // Two that have the same, among others that have their own.
    const warned = vi.spyOn(console, 'warn')
    const [one, two, three] = [['One', 'own'], ['Two', 'same'], ['Three', 'same']].map(([title, key]) => leading(title, { key }))
    const { links, becomes } = await drawn([one, two, three])
    await becomes([two, three, one])
    expect([links().map((link) => link.querySelector('bdi')!.textContent), warned.mock.calls]).toEqual([['Two', 'Three', 'One'], []])
  })
})

describe('a link in a place that tells what of it is in the open', () => {
  const OPEN: OpenPart = { top: 100, bottom: 500 }
  const taking = (links: HTMLElement[]) => links.flatMap((link) => (classes(link).includes('pointer-events-none') ? [] : [link.querySelector('bdi')!.textContent]))

  it('takes a press while any of its own words can be read there, and none while none can, as it is told anew; and a key wherever it stands', async () => {
    const tops: Record<string, number> = { One: 60, Two: 60, 'Facts of two': 100, Three: 300, Four: 520, 'It could not be done.': 300 }
    boxes = lineBoxes((words) => (words in tops ? [tops[words], 20] : undefined))
    const items = [leading('One', { facts: null, error: 'It could not be done.' }), leading('Two', { facts: 'Facts of two' }), leading('Three', { facts: null }), leading('Four', { facts: null })].map((item) => ({ ...item, key: item.title }))
    const { said, links, tell, becomes } = await drawn(items, OPEN)
    expect(taking(links())).toEqual(['Two', 'Three'])
    for (const words of Object.keys(tops)) tops[words] -= 200
    await tell(OPEN)
    expect(taking(links())).toEqual(['Three', 'Four'])
    // One that is new, at the top, is read as the others are.
    tops.New = 0
    await becomes([leading('New', { facts: null, key: 'New' }), ...items])
    await tell(OPEN)
    expect(taking(links())).toEqual(['Three', 'Four'])
    // As a browser gives a key on a link: a click that no press is part of.
    links()[0].click()
    expect(said.map(([what, item]) => [what, (item as BlockItem).title])).toEqual([['open', 'New']])
  })

  it('is let go of as it leaves the list, so that where its words stand is asked no more', async () => {
    const asked: string[] = []
    boxes = lineBoxes((words) => {
      if (words) asked.push(words)
      return [300, 20]
    })
    const [one, two, three] = ['One', 'Two', 'Three'].map((title) => leading(title, { facts: null, key: title }))
    const { tell, becomes } = await drawn([one, two, three], OPEN)
    const read = async (items: BlockItem[]) => {
      await becomes(items)
      asked.length = 0
      await tell(OPEN)
      return asked.toSorted()
    }
    expect([await read([one, three]), await read([three]), await read([two, three])]).toEqual([['One', 'Three'], ['Three'], ['Three', 'Two']])
  })

  it('takes every press before that place has been measured, and where there is none', async () => {
    boxes = lineBoxes((words) => (words === 'One' ? [-100, 20] : undefined))
    for (const open of [null, undefined]) expect(taking((await drawn([leading('One')], open)).links())).toEqual(['One'])
  })
})
