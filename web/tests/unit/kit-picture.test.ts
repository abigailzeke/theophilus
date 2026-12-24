// The kit's Picture, as jsdom sees it: a file's picture in the place its
// caller's class gives it, which stays where the picture cannot be loaded,
// with a file's icon in it or with nothing; and when a lost one is tried
// again. How it looks is held where it is drawn, by the drives of the kit's
// blocks and of a panel's tile and capsule.

import { h, nextTick, reactive } from 'vue'
import { afterEach, expect, it } from 'vitest'
import { Picture } from '../../src/components/ui/picture'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// Two of them given the same, the second with `marksLost`: what each draws,
// a picture by its address and an icon by its handle.
async function two() {
  const given = reactive({ src: '/one.png', of: 1, other: 1 })
  made = await mount(() => [false, true].map((marksLost) => h(Picture, { src: given.src, of: given.of, marksLost, class: 'size-10 rounded-sm', title: String(given.other) })))
  const places = [...made.root.children]
  const drawn = () => places.map((place) => [...place.children].map((each) => each.getAttribute('src') ?? each.getAttribute('data-slot')))
  const lose = async () => {
    for (const image of made!.root.querySelectorAll('img')) image.dispatchEvent(new Event('error'))
    await nextTick()
  }
  return { given, places, drawn, lose }
}

it('is a picture alone in the place it is given, which a screen reader passes over', async () => {
  const { places, drawn } = await two()
  expect(drawn()).toEqual([['/one.png'], ['/one.png']])
  for (const place of places) {
    expect([place.getAttribute('aria-hidden'), place.querySelector('img')!.getAttribute('alt')]).toEqual(['true', ''])
    expect(classes(place)).toEqual(expect.arrayContaining(['size-10', 'rounded-sm', 'bg-muted']))
  }
})

it('keeps its place where the picture cannot be loaded, empty, or with a file’s icon where it is to be marked', async () => {
  const { places, drawn, lose } = await two()
  await lose()
  expect([drawn(), [...made!.root.children].every((place, at) => place === places[at])]).toEqual([[[], ['picture-lost']], true])
})

it('is tried again when it is another picture, or when what it was read with is read again, and not when it is only drawn again', async () => {
  const { given, places, drawn, lose } = await two()
  await lose()
  given.other = 2
  await nextTick()
  expect([places[0].getAttribute('title'), drawn()]).toEqual(['2', [[], ['picture-lost']]])
  given.of = 2
  await nextTick()
  expect(drawn()).toEqual([['/one.png'], ['/one.png']])
  await lose()
  given.src = '/two.png'
  await nextTick()
  expect(drawn()).toEqual([['/two.png'], ['/two.png']])
  // One that was loaded is the same element still.
  const loaded = places[0].querySelector('img')
  given.of = 3
  await nextTick()
  expect(places[0].querySelector('img') === loaded).toBe(true)
})
