// The kit's Skeleton, kit/pages/skeleton.vue, driven by e2e/kit.mjs in each
// of its modes: a line of the meter's track at its caller's size, never
// wider than its room, that breathes, and is still under reduced motion.
export default async function skeleton({ page, mode, check, state, section, settle }) {
  for (const each of ['skeleton-line', 'skeleton-lines', 'skeleton-narrow']) {
    const problems = await page.$eval(state(each), look)
    check(`${each}: each line of the meter's track, round at its ends, at its caller's size and no wider than its room, breathing`, problems.length === 0, problems.join(' | '))
  }
  const heard = await page.accessibility.snapshot({ root: await page.$(state('skeleton-lines')) })
  check('a screen reader passes over it', !heard?.children?.length, JSON.stringify(heard))
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
  await settle()
  const moving = await page.$$eval(`${section} [data-slot=skeleton]`, (lines) => lines.filter((line) => line.getAnimations().length || getComputedStyle(line).opacity !== '1').length)
  check('it is still under reduced motion', moving === 0, `${moving} moving`)
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }])
  await settle()
}

// Runs in the page, on a skeleton's state.
function look(root) {
  const { colour } = window.e2e
  const room = root.clientWidth - parseFloat(getComputedStyle(root).paddingLeft) * 2
  return [...root.querySelectorAll('[data-slot=skeleton]')].flatMap((line, at) => {
    const problems = []
    const style = getComputedStyle(line)
    const box = { width: line.offsetWidth, height: line.offsetHeight }
    const wanted = [...line.classList].map((name) => /^([hw])-(\d+(?:\.\d+)?)$/.exec(name)).filter(Boolean)
    for (const [, side, step] of wanted) {
      const size = side === 'w' ? Math.min(Number(step) * 4, room) : Number(step) * 4
      if (Math.abs(box[side === 'w' ? 'width' : 'height'] - size) > 1) problems.push(`line ${at + 1} ${box.width} by ${box.height}`)
    }
    if (style.backgroundColor !== colour('meter-track') || parseFloat(style.borderTopLeftRadius) < box.height / 2) problems.push(`line ${at + 1} in ${style.backgroundColor}, its corner ${style.borderTopLeftRadius}`)
    if (!line.getAnimations().some((animation) => animation.effect.getTiming().iterations === Infinity && animation.effect.getKeyframes().some((frame) => 'opacity' in frame))) problems.push(`line ${at + 1} does not breathe`)
    return problems
  })
}
