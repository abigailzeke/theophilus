// The kit's Monogram, kit/pages/monogram.vue, driven by e2e/kit.mjs in each
// of its modes: a circle whose letters stand in its middle and follow its
// size, on the theme's sunken ground or its caller's, and nothing of which
// a screen reader hears.
const EACH = [
  { state: 'monogram-two', letters: 'CL', width: 40, ground: 'sunken' },
  { state: 'monogram-one', letters: 'N', width: 40, ground: 'sunken' },
  { state: 'monogram-many', letters: 'ÉT', width: 40, ground: 'sunken' },
  { state: 'monogram-none', letters: '', width: 40, ground: 'sunken' },
  { state: 'monogram-sized', letters: 'CL', width: 64, ground: 'background' },
]

export default async function monogram({ page, check, state, section }) {
  for (const each of EACH) {
    const problems = await page.$eval(state(each.state), look, each)
    check(`${each.state}: a circle ${each.width} wide, ${each.letters ? `“${each.letters}” in its middle, semibold in grey, 36 hundredths of its width` : 'with no letters'}, on the ground it is given`, problems.length === 0, problems.join(' | '))
  }
  const heard = JSON.stringify(await page.accessibility.snapshot({ root: await page.$(section) }))
  check('a screen reader passes over every one', !/"name":"(CL|N|ÉT)"/.test(heard), heard.slice(0, 300))
}

// Runs in the page, on a monogram's state.
function look(root, meant) {
  const { colour } = window.e2e
  const problems = []
  const circle = root.querySelector('[data-slot=monogram]')
  const letters = circle.firstElementChild
  const [box, style, words] = [circle.getBoundingClientRect(), getComputedStyle(circle), getComputedStyle(letters)]
  const inner = letters.getBoundingClientRect()
  if (Math.abs(box.width - meant.width) > 0.5 || Math.abs(box.height - meant.width) > 0.5 || parseFloat(style.borderTopLeftRadius) < box.width / 2) problems.push(`${box.width} by ${box.height}, its corner ${style.borderTopLeftRadius}`)
  if (style.backgroundColor !== colour(meant.ground)) problems.push(`on ${style.backgroundColor}`)
  if (letters.textContent.trim() !== meant.letters) problems.push(`its letters "${letters.textContent.trim()}"`)
  if (words.color !== colour('muted-foreground') || words.fontWeight !== '600' || Math.abs(parseFloat(words.fontSize) - meant.width * 0.36) > 0.1) problems.push(`its letters ${words.fontSize} ${words.fontWeight} ${words.color}`)
  if (meant.letters && (Math.abs(inner.left + inner.width / 2 - box.left - box.width / 2) > 0.5 || Math.abs(inner.top + inner.height / 2 - box.top - box.height / 2) > 0.5)) problems.push('its letters not in its middle')
  return problems
}
