// The kit's block of a day in rows, kit/pages/block-schedule.vue, driven by
// e2e/kit.mjs in each of its modes: whole, its day over its first group, each
// group's title, its rows in one column of when they are, with a hairline
// between them, when each ends, and how each stands; the line that says what is
// not there; and where it is too narrow for that column, when a thing is over
// its title. In short, rows of one line and one height with no hairline, from the
// top down, and lower where the place is; words that are too long; the row that
// counts the rest, pressed, and focused by a key; and rows of two lines. A thing
// that takes another place, which glides there from where it was, and is there at
// once for a reader who asked for less motion. The order in which Chrome's
// accessibility tree has it. And the word that says what is under way: its
// contrast in both themes, and that of the line round it in dark, from pixels.
import { moreLook, rowRing } from './block-look.mjs'
import { inksBack, inksOff, leastUnder, lineSeen } from '../pixels.mjs'

// The theme's --transition-duration-base.
const BASE = 180

export default async function blockSchedule(kit) {
  const { page, mode, check, state, press, tabTo, settle } = kit
  const at = (each) => state(`block-schedule-${each}`)
  for (const each of ['whole', 'rest', 'untimed', 'long']) {
    const problems = [...await page.$eval(at(each), wholeLook), ...await page.$eval(at(each), wordsLook)]
    check(`block-schedule-${each}: the day over its first group and each group's own title after it, in grey; rows 44 tall at the least, split by a hairline as wide as they are; when each thing is in one column of 48, its title 12 after that, or from the row's start where it has no when, and how it stands at the row's end; and when it ends under when it is, smaller and in grey`, problems.length === 0, problems.join(' | '))
  }
  const narrow = await page.$eval(at('narrow'), overLook)
  check('block-schedule-narrow: when each thing is stands over its title, in the text\'s size, where the block is too narrow for a column', narrow.length === 0, narrow.join(' | '))
  for (const [each, height] of [['six', 38], ['two', 38], ['part', 38], ['low', null], ['short-long', 38], ['stacked', 76], ['moved', 38]]) {
    const problems = [...await page.$eval(at(each), shortLook, height), ...await page.$eval(at(each), wordsLook)]
    check(`block-schedule-${each}: in short, ${height ? `rows of ${height}` : 'rows of one height, lower than 38 where the place is'}, from the top down, with no hairline and nothing past the place, each of one line, or of two where when it is stands over it, a title that runs on ended by an ellipsis, and no title of a group nor when one ends`, problems.length === 0, problems.join(' | '))
  }
  const more = `${at('part')} [data-slot=block-more]`
  const counts = await page.$eval(more, moreLook)
  check('block-schedule-part: under them the row that counts the rest, as wide as they are, its arrow at its end', counts.length === 0, counts.join(' | '))
  await press(more)
  const pressed = await page.$eval(at('part'), (root) => root.dataset.more)
  await tabTo(more)
  await settle()
  const ring = await page.$eval(more, rowRing)
  await page.keyboard.press('Enter')
  const byKey = await page.$eval(at('part'), (root) => root.dataset.more)
  check('block-schedule-part: a press on that row is said once, by a finger and by a key, and focused by the keyboard it has the theme\'s ring', pressed === '1' && byKey === '2' && ring.length === 0, JSON.stringify({ pressed, byKey, ring }))
  await page.evaluate(() => document.activeElement?.blur())

  // What is heard, in the order it is heard in: when, what, how it stands.
  const heard = async (each) => heardIn(await page.accessibility.snapshot({ root: await page.$(`${at(each)} [data-slot=block-schedule]`), interestingOnly: false }))
  const whole = await heard('whole')
  const meant = ['heading Today, Thursday 15 April', 'list', 'item 07:00 to 07:30, Thing 1 Done', 'item 08:00 to 08:45, Thing 2 Now', 'item 09:30, Thing 3', 'item 14 April to 30 September, Thing 4 Now', 'heading No time set', 'list', 'item Thing 5', 'item Thing 6 Done']
  check('block-schedule-whole: is heard as a heading and a list for each group, each thing by when it is, what it is and how it stands, and no mark in it', JSON.stringify(whole) === JSON.stringify(meant), JSON.stringify(whole))
  const part = await heard('part')
  check('block-schedule-part: is heard as a list of what is shown, and the row that counts the rest as a control', JSON.stringify(part) === JSON.stringify(['list', 'item 07:00, Thing 1 Done', 'item 08:00 to 08:45, Thing 2 Now', 'item 09:30, Thing 3', 'item 14 Apr, Thing 4', 'item Today, Thing 5', 'button 5 more items · 2 done']), JSON.stringify(part))

  await moved(kit, at('moved'))

  for (const each of ['whole', 'six']) await capsuleSeen(kit, `block-schedule-${each}`, at(each))
}

// The word that says what is under way, in the first thing of `where` that is, in
// `named`: its contrast on its capsule, and, in dark, that of the line round it
// with what is on either side, from pixels.
export async function capsuleSeen({ page, mode, check }, named, where) {
  const [held, capsule] = ['[data-slot=block-stands]', '[data-slot=badge]'].map((part) => `${where} [data-stands=now] ${part}`)
  const isDark = (mode.chosen ?? mode.scheme) === 'dark'
  await page.$eval(capsule, (badge) => badge.scrollIntoView({ block: 'center' }))
  const inks = await inksOff(page, held)
  const [{ ratio }] = await leastUnder(page, inks)
  await inksBack(page, held)
  const line = isDark ? await lineSeen(page, capsule) : null
  console.log(`  ${named}, ${mode.name}: from pixels, the word for what is under way ${ratio.toFixed(2)} to 1${isDark ? `, and the line round it ${line} to 1` : ''}`)
  const isBare = await page.$eval(capsule, (badge) => getComputedStyle(badge).boxShadow === 'none')
  check(`${named}: the word for what is under way has 4.5 to 1 on its capsule${isDark ? ', and the line round that 3 to 1 with what is on either side of it' : ', which has no line round it'}, from pixels`, ratio >= 4.5 && (isDark ? line >= 3 : isBare), JSON.stringify({ ratio, line, isBare }))
}

// The words of a part of the accessibility tree, a heading, a list, an item or
// a control at a time.
function heardIn(node) {
  const words = (each) => (each.role === 'StaticText' ? [each.name] : (each.children ?? []).flatMap(words))
  const said = { heading: 'heading', listitem: 'item', button: 'button' }[node?.role]
  if (said) return [`${said} ${words(node).join(' ').replace(/\s+/g, ' ').trim()}`]
  return [...(node?.role === 'list' ? ['list'] : []), ...(node?.children ?? []).flatMap(heardIn)]
}

// The day whose fourth thing comes to be its second, and whose last goes: how
// each row is on its way as that is drawn, and where it stands at the end; and
// then the same back again, with less motion.
async function moved({ page, mode, check, settle }, where) {
  await page.$eval(where, (root) => root.scrollIntoView({ block: 'center' }))
  const go = () => page.$eval(where, async (root) => {
    const rows = () => [...root.querySelectorAll('[data-slot=block-scheduled]')]
    const before = new Map(rows().map((row) => [row, row.getBoundingClientRect().top]))
    root.dispatchEvent(new CustomEvent('kit-move'))
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    const ways = rows().map((row) => {
      const [way] = row.getAnimations()
      const name = row.querySelector('[data-slot=block-what]').textContent.trim()
      if (!way) return [name, null]
      const { duration } = way.effect.getTiming()
      const from = parseFloat(way.effect.getKeyframes()[0].translate.split(' ')[1])
      way.finish()
      return [name, duration, Math.abs(before.get(row) - row.getBoundingClientRect().top - from) < 0.6]
    })
    return ways
  })
  const glided = await go()
  await settle()
  check('block-schedule-moved: a thing that takes another place glides there from where it was, in the theme\'s time, and so does each that makes room for it, and none that stays', JSON.stringify(glided) === JSON.stringify([['Thing 1', null], ['Thing 4', BASE, true], ['Thing 2', BASE, true], ['Thing 3', BASE, true], ['Thing 5', null]]), JSON.stringify(glided))
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
  const atOnce = await go()
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }])
  check('block-schedule-moved: with less motion asked for each stands in its place at once', atOnce.length === 6 && atOnce.every(([, duration]) => duration === null), JSON.stringify(atOnce))
}

// Runs in the page, on a day that is drawn whole.
function wholeLook(root) {
  const { colour } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.6
  const block = root.querySelector('[data-slot=block-schedule]')
  const room = { left: block.getBoundingClientRect().left + 16, right: block.getBoundingClientRect().right - 16 }
  const titles = [...block.querySelectorAll('h3, h4')]
  if (titles[0]?.localName !== 'h3' || titles.slice(1).some((title) => title.localName !== 'h4')) problems.push(`titled ${titles.map((title) => title.localName).join(', ')}`)
  for (const title of titles) if (!near(title.getBoundingClientRect().left, room.left)) problems.push(`a title from ${title.getBoundingClientRect().left - room.left}`)
  for (const list of block.querySelectorAll('ol')) {
    const rows = [...list.children]
    for (const [at, row] of rows.entries()) {
      const said = (what) => problems.push(`row "${row.textContent.trim().slice(0, 14)}": ${what}`)
      const [box, style] = [row.getBoundingClientRect(), getComputedStyle(row)]
      if (!near(box.left, room.left) || !near(box.right, room.right) || box.height < 43.5) said(`${box.width} by ${box.height} from ${box.left - room.left}`)
      const isClosed = style.borderBottomWidth === '1px' && style.borderBottomColor === colour('border-subtle')
      if (at < rows.length - 1 ? !isClosed : style.borderBottomWidth !== '0px') said(`closed by ${style.borderBottomWidth} ${style.borderBottomColor}`)
      const [when, what, stands, until] = ['block-when', 'block-what', 'block-stands', 'block-until'].map((slot) => row.querySelector(`[data-slot=${slot}]`))
      const words = what.getBoundingClientRect()
      if (!near(words.left, room.left + (when ? 60 : 0))) said(`its title from ${words.left - room.left}`)
      if (when && !near(when.getBoundingClientRect().left, room.left)) said(`its when from ${when.getBoundingClientRect().left - room.left}`)
      if (when && when.scrollWidth > 58) said(`its when ${when.scrollWidth} wide`)
      if (until && (until.getBoundingClientRect().top < words.top + 18 || !near(until.getBoundingClientRect().left, room.left))) said('its end not under its when')
      if (stands && (!near(stands.getBoundingClientRect().right, room.right) || words.right > stands.getBoundingClientRect().left - 11)) said(`how it stands ends ${room.right - stands.getBoundingClientRect().right} from the row's end`)
    }
  }
  return problems
}

// Runs in the page, on a day too narrow for a column.
function overLook(root) {
  const problems = []
  for (const row of root.querySelectorAll('[data-slot=block-scheduled]')) {
    const [when, what] = ['block-when', 'block-what'].map((slot) => row.querySelector(`[data-slot=${slot}]`))
    if (!when) continue
    const [over, under] = [when, what].map((each) => each.getBoundingClientRect())
    if (over.bottom > under.top + 0.5 || Math.abs(over.left - under.left) > 0.5 || getComputedStyle(when).fontSize !== window.e2e.themed('font-size', '--text-sm')) problems.push(`"${what.textContent.trim()}" from ${under.left}, ${under.top}, its when to ${over.right}, ${over.bottom}`)
  }
  return problems
}

// Runs in the page, on a day in short.
function shortLook(root, height) {
  const problems = []
  const card = root.querySelector('[data-slot=card]').getBoundingClientRect()
  const rows = [...root.querySelectorAll('[data-slot=block-scheduled]')]
  const boxes = rows.map((row) => row.getBoundingClientRect())
  const [first] = boxes
  for (const [at, box] of boxes.entries()) {
    const said = (what) => problems.push(`row ${at + 1}: ${what}`)
    if (Math.abs(box.height - (height ?? first.height)) > 0.6 || (!height && box.height > 37.5)) said(`${box.height} high`)
    if (Math.abs(box.top - first.top - at * first.height) > 0.6) said(`from ${box.top - first.top}`)
    if (getComputedStyle(rows[at]).borderBottomWidth !== '0px') said('closed by a hairline')
    const what = rows[at].querySelector('[data-slot=block-what]')
    const words = what.getBoundingClientRect()
    if (words.height > 21 || words.top < box.top || words.bottom > box.bottom) said(`its title ${words.height} high, from ${words.top - box.top}`)
    if (what.scrollWidth > what.clientWidth && getComputedStyle(what).textOverflow !== 'ellipsis') said('its title cut with no ellipsis')
  }
  if (first.top < card.top - 0.5 || first.top > card.top + 2 || boxes.at(-1).bottom > card.bottom + 0.5) problems.push(`from ${first.top - card.top} to ${card.bottom - boxes.at(-1).bottom} above the foot of its place`)
  if (root.querySelector('h3, h4, [data-slot=block-until]')) problems.push('has a title, or when one ends')
  return problems
}

// Runs in the page: the words of a day by their size, their weight and colour.
function wordsLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (selector, size, weight, ink) => {
    for (const element of root.querySelectorAll(selector)) {
      const style = getComputedStyle(element)
      const found = [style.fontSize, style.fontWeight, style.color].join(' ')
      const meant = [themed('font-size', size), weight, colour(ink)].join(' ')
      if (found !== meant) problems.push(`${selector}: ${found}, not ${meant}`)
    }
  }
  const isShort = !root.querySelector('h3, h4')
  const isStacked = root.dataset.testid.endsWith('stacked')
  want('h3, h4', '--text-sm', '500', 'muted-foreground')
  want('[data-slot=block-when]', isStacked ? '--text-xs' : '--text-sm', '400', isShort ? 'muted-foreground' : 'foreground')
  want('[data-slot=block-until]', '--text-xs', '400', 'muted-foreground')
  want('[data-slot=block-scheduled]:not([data-stands]) [data-slot=block-what]', '--text-control', '500', 'foreground')
  want('[data-stands=now] [data-slot=block-what]', '--text-control', '600', 'foreground')
  want('[data-stands=done] [data-slot=block-what]', '--text-control', '400', 'muted-foreground')
  want('[data-slot=block-rest]', '--text-sm', '400', 'muted-foreground')
  return problems
}
