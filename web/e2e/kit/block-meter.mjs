// The kit's block of a meter, kit/pages/block-meter.vue, driven by
// e2e/kit.mjs in each of its modes: its room, and that of the pairs under
// it, by block-look.mjs; and its bar, drawn as the display page's steps
// hold the App's bar to be, named by its label.
import { blocksLook, endsLook, wordsLook } from './block-look.mjs'

const METERS = [
  { state: 'block-meter-none-spent', value: 0, filled: 0, pairs: false },
  { state: 'block-meter-under-one', value: 0, filled: 1, pairs: false },
  { state: 'block-meter-pairs', value: 37, filled: 37, pairs: true },
  { state: 'block-meter-full', value: 100, filled: 100, pairs: true },
]

export default async function blockMeter(kit) {
  const { page, check, state } = kit
  for (const each of METERS) {
    const problems = [...await page.$eval(state(each.state), blocksLook), ...await page.$eval(state(each.state), wordsLook), ...await page.$eval(state(each.state), endsLook), ...await page.$eval(state(each.state), meterLook, each)]
    check(`${each.state}: a group of its card, its bar the block's width less its room, a meter at ${each.value} of 100 named by its label and filled to ${each.filled}${each.pairs ? ', its pairs under a hairline' : ', and nothing under it'}`, problems.length === 0, problems.join(' | '))
  }
}

// Runs in the page, on a meter's state: the meter's name and value, its bar
// and its fill, by the boxes drawn, and whether pairs stand under it.
function meterLook(root, meant) {
  const { colour } = window.e2e
  const problems = []
  const meter = root.querySelector('[role=meter]')
  const [track, fill] = meter.querySelectorAll('rect')
  const block = root.querySelector('[data-slot=block-meter]').getBoundingClientRect()
  const bar = meter.getBoundingClientRect()
  if (document.getElementById(meter.getAttribute('aria-labelledby'))?.textContent !== 'A part of it') problems.push('not named by its label')
  if (meter.getAttribute('aria-valuenow') !== String(meant.value)) problems.push(`its value ${meter.getAttribute('aria-valuenow')}`)
  if (Math.abs(bar.width - (block.width - 32)) > 0.5 || Math.abs(bar.height - 6) > 0.5) problems.push(`its bar ${bar.width} by ${bar.height} in a block of ${block.width}`)
  if (getComputedStyle(track).fill !== colour('meter-track')) problems.push(`its track ${getComputedStyle(track).fill}`)
  const filled = fill ? (fill.getBoundingClientRect().width / bar.width) * 100 : 0
  if (Math.abs(filled - meant.filled) > 0.5 || (fill && getComputedStyle(fill).fill !== colour('meter'))) problems.push(`filled to ${filled} in ${fill && getComputedStyle(fill).fill}`)
  if (Boolean(root.querySelector('[data-slot=block-pairs]')) !== meant.pairs) problems.push('its pairs')
  return problems
}
