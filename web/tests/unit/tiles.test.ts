// The conversation's tiles in one place (lib/tiles.ts): each speaker's
// tone, the quiet one an earlier session's own on each side; the outer
// corners of a grid of pictures, the tile's at each corner of the grid
// and none inside; and a picture alone sized to its own proportions,
// never cropped, within 256 by 320. The looks themselves are held from
// computed style by e2e/files.mjs and e2e/messages-look.mjs.

import { describe, expect, it } from 'vitest'
import { ALONE, aloneSize, gridCorners, toneClasses, toneOf } from '../../src/lib/tiles'

describe('the tones', () => {
  it('are each side’s, and an earlier session’s each side’s own', () => {
    expect([toneOf('user'), toneOf('agent'), toneOf('user', true), toneOf('agent', true)]).toEqual(['user', 'agent', 'quietUser', 'quietAgent'])
    expect(toneClasses('quietUser')).toContain('bg-primary-subtle')
    expect(toneClasses('quietAgent')).toContain('bg-muted')
  })
})

describe('a grid of pictures', () => {
  const corners = (count: number) => Array.from({ length: count }, (_, index) => gridCorners(count, index).split(' ').filter(Boolean).sort())

  it('gives the tile’s corner to each picture at a corner of the grid, and none inside', () => {
    expect(corners(2)).toEqual([['rounded-bl-tile', 'rounded-tl-tile'], ['rounded-br-tile', 'rounded-tr-tile']])
    expect(corners(4)).toEqual([['rounded-tl-tile'], ['rounded-tr-tile'], ['rounded-bl-tile'], ['rounded-br-tile']])
    expect(corners(5)).toEqual([['rounded-tl-tile', 'rounded-tr-tile'], [], [], ['rounded-bl-tile'], ['rounded-br-tile']])
    expect(corners(3)).toEqual([['rounded-tl-tile', 'rounded-tr-tile'], ['rounded-bl-tile'], ['rounded-br-tile']])
  })
})

describe('a picture alone', () => {
  it('is sized to its own proportions within 256 by 320, never cropped, and a square where its sides are not known', () => {
    expect(ALONE).toEqual({ width: 256, height: 320 })
    expect(aloneSize(1600, 1000)).toEqual({ width: 256, height: 160 })
    // A phone's screenshot, 1,170 by 2,532: 320 tall, and as wide as that
    // makes it.
    expect(aloneSize(1170, 2532)).toEqual({ width: 148, height: 320 })
    expect(aloneSize(1200, 1500)).toEqual({ width: 256, height: 320 })
    expect(aloneSize(null, null)).toEqual({ width: 256, height: 256 })
  })
})
