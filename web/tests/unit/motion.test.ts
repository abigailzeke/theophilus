// Whether less motion was asked for, and the glide that is then none
// (lib/motion.ts), with the browser's animations held by the test.

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { glide, glideAll, reducedMotion } from '../../src/lib/motion'
import { media } from './media'

const animate = vi.fn()
let element: HTMLElement
beforeEach(() => {
  animate.mockReset()
  Object.assign(Element.prototype, { animate, getAnimations: () => [] })
  element = document.createElement('div')
  element.style.transition = 'none 0.25s linear'
  document.body.append(element)
})
afterEach(() => {
  element.remove()
  media(() => false)
})

describe('less motion', () => {
  it('is asked for only where the browser says so, and not where it cannot', () => {
    const without = window.matchMedia
    Reflect.deleteProperty(window, 'matchMedia')
    const cannot = reducedMotion()
    window.matchMedia = without
    media((query) => query === '(prefers-reduced-motion: reduce)')
    const asked = reducedMotion()
    media(() => false)
    expect([cannot, asked, reducedMotion()]).toEqual([false, true, false])
  })
})

describe('a glide', () => {
  it('goes from where it is told to its place, in the time and by the curve of the element\'s own transitions', () => {
    vi.spyOn(window, 'getComputedStyle').mockReturnValueOnce({ transitionDuration: '0.25s', transitionTimingFunction: 'linear' } as CSSStyleDeclaration)
    glide(element, { translate: '4px 8px', scale: '1.03' })
    expect(animate.mock.calls).toEqual([[[{ translate: '4px 8px', scale: '1.03' }, { translate: '0 0', scale: '1' }], { duration: 250, easing: 'linear' }]])
  })

  it('is none under reduced motion, nor for what has left the page', async () => {
    media((query) => query.includes('reduce'))
    glide(element, { translate: '4px 8px' })
    await glideAll([element], () => Promise.resolve())
    media(() => false)
    element.remove()
    glide(element, { translate: '4px 8px' })
    expect(animate).not.toHaveBeenCalled()
  })

  it('of several begins where each is seen, one still on its way from where it had got to, and none that stays glides', async () => {
    // Its place, and how far a glide that still runs draws it from there.
    let place = 100
    let off = 30
    element.getBoundingClientRect = () => ({ left: 0, top: place + off }) as DOMRect
    element.getAnimations = () => [{ cancel: () => (off = 0) } as unknown as Animation]
    const still = document.createElement('div')
    document.body.append(still)
    await glideAll([element, still], async () => void (place = 300))
    still.remove()
    expect(animate.mock.calls.map(([frames]) => frames[0])).toEqual([{ translate: '0px -170px' }])
  })
})
