// The kit's page of the three dots, kit/pages/typing-dots.vue, driven by
// e2e/kit.mjs in each of its modes. Read from computed style: three round
// dots of 6 in the theme's grey, 5 apart, in a row of 24, a line of the
// body's words, so that a tile of them is as tall as a tile of one line; a
// screen reader passes over them; they move, each beginning 150 ms after
// the one before; and under reduced motion they stand still, fading from
// the first to the last. Their reader is exported, and the drives of the
// conversation read its dots by it.

export default async function typingDots(kit) {
  const { page, mode, check, state, settle, shoot } = kit

  for (const each of ['typing-dots-default', 'typing-dots-tile']) {
    const drawn = await page.$eval(`${state(each)} [data-slot=typing-dots]`, dotsLook)
    check(`${each}: three round dots of 6 in the theme's grey, 5 apart, in a row of 24, passed over by a screen reader`, drawn.length === 0, drawn.join(' | '))
    const moving = await page.$eval(`${state(each)} [data-slot=typing-dots]`, dotsMove)
    check(`${each}: each dot moves, 150 ms after the one before it`, moving.length === 0, moving.join(' | '))
  }

  const heights = await page.$$eval(`${state('typing-dots-tile')} > div`, (tiles) => tiles.map((tile) => tile.getBoundingClientRect().height))
  check('typing-dots-tile: as tall as a tile of one line, which takes its place', heights.length === 2 && Math.abs(heights[0] - heights[1]) < 0.5, JSON.stringify(heights))

  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
  await settle()
  const still = await page.$eval(`${state('typing-dots-tile')} [data-slot=typing-dots]`, dotsStill)
  check('typing-dots-tile: still under reduced motion, fading from the first to the last', still.length === 0, still.join(' | '))
  await shoot(state('typing-dots-tile'), 'kit-typing-dots-tile-reduced-motion')
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }])
  await settle()
}

// Runs in the page, on the dots: what is not drawn as they are.
export function dotsLook(dots) {
  const { colour } = window.e2e
  const problems = []
  const each = [...dots.querySelectorAll('[data-slot=typing-dot]')]
  if (each.length !== 3) problems.push(`${each.length} dots`)
  if (dots.getAttribute('aria-hidden') !== 'true') problems.push(`heard: aria-hidden ${dots.getAttribute('aria-hidden')}`)
  if (Math.abs(dots.getBoundingClientRect().height - 24) > 0.5) problems.push(`a row ${dots.getBoundingClientRect().height} tall`)
  each.forEach((dot, index) => {
    const style = getComputedStyle(dot)
    if (style.width !== '6px' || style.height !== '6px') problems.push(`dot ${index + 1} ${style.width} by ${style.height}`)
    if (parseFloat(style.borderTopLeftRadius) < 3) problems.push(`dot ${index + 1}, its corner ${style.borderTopLeftRadius}`)
    if (style.backgroundColor !== colour('muted-foreground')) problems.push(`dot ${index + 1} in ${style.backgroundColor}`)
    if (index && Math.abs(dot.offsetLeft - each[index - 1].offsetLeft - 11) > 0.5) problems.push(`dot ${index + 1} ${dot.offsetLeft - each[index - 1].offsetLeft - 6} from the one before`)
  })
  return problems
}

// Runs in the page, on the dots: whether each moves, by its animation and
// by its look read again and again for half a second.
async function dotsMove(dots) {
  const each = [...dots.querySelectorAll('[data-slot=typing-dot]')]
  const problems = []
  const seen = each.map(() => new Set())
  each.forEach((dot, index) => {
    const { animationName, animationIterationCount, animationPlayState, animationDelay } = getComputedStyle(dot)
    if (animationName !== 'enter' || animationIterationCount !== 'infinite' || animationPlayState !== 'running') problems.push(`dot ${index + 1}, its animation ${animationName} ${animationIterationCount} ${animationPlayState}`)
    if (parseFloat(animationDelay) !== index * 0.15) problems.push(`dot ${index + 1} begins after ${animationDelay}`)
  })
  for (let round = 0; round < 10; round += 1) {
    each.forEach((dot, index) => seen[index].add(`${getComputedStyle(dot).opacity} ${getComputedStyle(dot).transform}`))
    await new Promise((resolve) => setTimeout(resolve, 50))
  }
  seen.forEach((looks, index) => {
    if (looks.size < 2) problems.push(`dot ${index + 1} does not move: ${[...looks]}`)
  })
  return problems
}

// Runs in the page, on the dots, under reduced motion: whether each stands
// still, at a strength of its own.
export async function dotsStill(dots) {
  const each = [...dots.querySelectorAll('[data-slot=typing-dot]')]
  const looks = () => each.map((dot) => [getComputedStyle(dot).animationName, getComputedStyle(dot).opacity, getComputedStyle(dot).transform].join(' '))
  const first = looks()
  await new Promise((resolve) => setTimeout(resolve, 200))
  const wanted = ['0.9', '0.6', '0.35'].map((opacity) => `none ${opacity} none`)
  return JSON.stringify(first) === JSON.stringify(wanted) && JSON.stringify(looks()) === JSON.stringify(first) ? [] : [`${first}, then ${looks()}`]
}
