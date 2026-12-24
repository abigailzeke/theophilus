// The kit's Monogram and Skeleton, as jsdom sees them: whose letters a
// monogram has, and that a screen reader passes over both. How they look is
// e2e/kit.mjs's to hold.

import { h } from 'vue'
import { expect, it } from 'vitest'
import { Monogram } from '../../src/components/ui/monogram'
import { Skeleton } from '../../src/components/ui/skeleton'
import { classes, mount } from './kit-mount'

it('a monogram is the first letters of a name’s first two words, in capitals, past whatever else a word begins with', async () => {
  const names = ['Casa Lucerna', 'Nina', 'nina moreau of Oltrarno', '“Élan” (the club)', 'e\u0301lan', '7 Bridges', 'Ελένη Κόντη', '  Nina   Moreau ', '\u202eNina', '& Sons', '***', '']
  const { root, unmount } = await mount(() => names.map((name) => h(Monogram, { name })))
  expect([...root.children].map((each) => each.textContent!.trim())).toEqual(['CL', 'N', 'NM', 'ÉT', 'E\u0301', '7B', 'ΕΚ', 'NM', 'N', 'S', '', ''])
  expect([...root.children].every((each) => each.getAttribute('aria-hidden') === 'true')).toBe(true)
  unmount()
})

it('each takes its size from its caller, and a skeleton is hidden from a screen reader', async () => {
  const { root, unmount } = await mount(() => [h(Monogram, { name: 'Nina', class: 'size-16' }), h(Skeleton, { class: 'h-4 w-28' })])
  const [monogram, skeleton] = [...root.children]
  expect([classes(monogram).filter((name) => name.startsWith('size-')), classes(skeleton).filter((name) => /^[hw]-/.test(name)), skeleton.getAttribute('aria-hidden')]).toEqual([['size-16'], ['h-4', 'w-28'], 'true'])
  unmount()
})
