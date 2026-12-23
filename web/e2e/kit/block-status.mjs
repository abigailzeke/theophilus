// The kit's block of a status, kit/pages/block-status.vue, driven by
// e2e/kit.mjs in each of its modes: its room and where its name and its
// badge stand, by block-look.mjs; each tone's badge, its fill, its words and
// its icon; a state of many words wrapped inside its badge; and what stands
// under it, as pairs or as a line.
import { blocksLook, endsLook, wordsLook } from './block-look.mjs'

// Each tone: its badge's fill and its words, by the theme's names.
const TONES = [
  { state: 'block-status-good', fill: 'primary-subtle', words: 'primary-text' },
  { state: 'block-status-waiting', fill: 'muted', words: 'muted-foreground' },
  { state: 'block-status-wanting', fill: 'warning-subtle', words: 'warning' },
  { state: 'block-status-wrong', fill: 'destructive-subtle', words: 'destructive' },
  { state: 'block-status-long', fill: 'primary-subtle', words: 'primary-text', wraps: true },
]

// Each second line: its state, what of the kit draws it, and its words.
const UNDER = [
  { state: 'block-status-pairs', slot: 'block-pairs', words: ['Changes again', 'A day at a time'] },
  { state: 'block-status-line', slot: 'block-text', words: ['Where to give it.'] },
]

export default async function blockStatus(kit) {
  const { page, check, state } = kit
  const icons = new Set()
  for (const tone of TONES) {
    const problems = [...await page.$eval(state(tone.state), blocksLook), ...await page.$eval(state(tone.state), wordsLook), ...await page.$eval(state(tone.state), endsLook), ...await page.$eval(state(tone.state), toneLook, tone)]
    check(`${tone.state}: a group of its card, its name in grey at the line's start and its state at the end, a badge ${tone.wraps ? 'whose words wrap inside it' : '20 tall'} in its tone with an icon of the small size`, problems.length === 0, problems.join(' | '))
    if (!tone.wraps) icons.add(await page.$eval(`${state(tone.state)} [data-slot=badge] svg`, (icon) => icon.innerHTML))
  }
  for (const each of UNDER) {
    const problems = [...await page.$eval(state(each.state), blocksLook), ...await page.$eval(state(each.state), wordsLook), ...await page.$eval(state(each.state), endsLook)]
    const drawn = await page.$eval(state(each.state), (root) => [...root.querySelector('[data-slot=block-status]').children].map((group) => [group.dataset.slot ?? group.localName, ...[...group.querySelectorAll('bdi')].map((words) => words.textContent)]))
    if (JSON.stringify(drawn.slice(1)) !== JSON.stringify([[each.slot, ...each.words]])) problems.push(`under it ${JSON.stringify(drawn.slice(1))}`)
    check(`${each.state}: its second line in a room of its own under a hairline, ${each.words.length === 2 ? 'a name in grey at the line\'s start and its value at the end' : 'as a line of words'}`, problems.length === 0, problems.join(' | '))
  }
  check('each tone has an icon of its own, so that none is told by its colour alone', icons.size === 4, String(icons.size))
}

// Runs in the page, on a status's state: its badge.
function toneLook(root, meant) {
  const { colour, themed } = window.e2e
  const problems = []
  const badge = root.querySelector('[data-slot=badge]')
  const style = getComputedStyle(badge)
  const box = badge.getBoundingClientRect()
  const words = badge.querySelector('bdi').getBoundingClientRect()
  const icon = badge.querySelector('svg').getBoundingClientRect()
  const side = parseFloat(themed('width', '--spacing-icon-sm'))
  if (style.backgroundColor !== colour(meant.fill) || style.color !== colour(meant.words)) problems.push(`${style.color} on ${style.backgroundColor}`)
  if (style.fontSize !== themed('font-size', '--text-xs') || style.fontWeight !== '600') problems.push(`its words ${style.fontSize} ${style.fontWeight}`)
  if (Math.abs(icon.width - side) > 0.5 || Math.abs(icon.height - side) > 0.5) problems.push(`its icon ${icon.width} by ${icon.height}`)
  if (meant.wraps ? box.height < 36 : Math.abs(box.height - 20) > 0.5) problems.push(`${box.height} tall`)
  if (words.top < box.top - 0.5 || words.bottom > box.bottom + 0.5 || words.left < icon.right || words.right > box.right) problems.push('its words not inside it')
  return problems
}
