// The kit's page of one thing quoted in the message box,
// kit/pages/quoted-item.vue, driven by e2e/kit.mjs in each of its modes: where
// its words, its file, its cross, its field and what is suggested stand; its
// words and its marks against what is behind them on the box's glass, from the
// pixels, at rest and with the pointer on what is suggested; a question at its longest, cut and
// whole; what a press on each of its controls says; that a suggestion is put in
// the field with the caret after it; the ring of each control; how a screen
// reader has it; and all of it at the widths of phones, and in text twice as
// large.
import { ringSeen } from '../pixels.mjs'
import { atWidths, fixtures, lowestOf, pointedAt, WIDTHS } from './panel-look.mjs'

export { fixtures }

const STATES = ['suggested', 'bare', 'answered', 'files', 'gone', 'long', 'asks-nothing'].map((state) => `quoted-item-${state}`)

export default async function quotedItem(kit) {
  const { page, mode, check, state, press, settle, shoot } = kit
  const said = (name) => page.$eval(state(`quoted-item-${name}`), (root) => root.dataset.said)
  const part = (name, handle, at = 1) => `${state(`quoted-item-${name}`)} [data-testid=quoted]:nth-child(${at}) [data-testid=quoted-${handle}]`

  for (const each of STATES) {
    const problems = await page.$eval(state(each), itemsLook)
    check(`${each}: the words behind the theme's rule, on two lines at the most, from where the field's own begin; its file and its cross at the row's end, 44 by 44; the field, where it asks, under them; and what is suggested at the field's end, or under it where there is no room`, problems.length === 0, problems.join(' | '))
  }
  // The kit's button draws every change of its look over a moment, that of its
  // words into nothing among them, which is how they are read.
  const still = (is) => page.$$eval(`${kit.section} [data-slot=button]`, (all, each) => all.forEach((button) => (button.style.transition = each ? 'none' : '')), is)
  await still(true)
  const rest = await lowestOf(page, STATES.map(state))
  check('each word holds 4.5 to 1 and each mark 3 to 1 against what is behind it, from the pixels', rest.problems.length === 0, rest.problems.join(' | '))
  if (!mode.viewport.hasTouch) {
    const under = await lowestOf(page, [state('quoted-item-suggested')], { at: pointedAt(kit, '[data-testid=quoted-suggestion]') })
    check(`and so with the pointer on what is suggested, at ${under.words.toFixed(2)} at the least`, under.problems.length === 0, under.problems.join(' | '))
    await page.mouse.move(0, 0)
  }
  await still(false)
  await settle()

  // At its longest, cut, and whole at a press.
  const lines = (at) => page.$eval(part('long', 'words', at), (words) => [words.localName, words.getAttribute('aria-expanded'), Math.round(words.querySelector('bdi').getBoundingClientRect().height / parseFloat(getComputedStyle(words).lineHeight)), words.querySelector('bdi').scrollHeight - words.querySelector('bdi').clientHeight > 1])
  const isCut = mode.viewport.hasTouch
  const cut = [await lines(1), await lines(2)]
  if (isCut) {
    await press(part('long', 'words'))
    const [, isWhole, tall, isMore] = await lines(1)
    await shoot(state('quoted-item-long'), 'kit-quoted-item-long-whole')
    await press(part('long', 'words'))
    check('long: cut at two lines, a press shows it whole, and another cuts it again', JSON.stringify(cut.map((each) => each.slice(0, 3))) === JSON.stringify([['button', 'false', 2], ['button', 'false', 2]]) && isWhole === 'true' && tall > 2 && !isMore && JSON.stringify(await lines(1)) === JSON.stringify(cut[0]), JSON.stringify({ cut, isWhole, tall, isMore, again: await lines(1) }))
  } else check('long: one that two lines hold is no control, and nothing of it is cut', cut.every(([name, , tall, isMore]) => tall <= 2 && (name === 'button') === isMore), JSON.stringify(cut))

  // What each control says.
  await press(part('suggested', 'suggestion'))
  const taken = await page.$eval(part('suggested', 'answer'), (field) => [field.value, document.activeElement === field, field.selectionStart, Boolean(field.closest('[data-testid=quoted]').querySelector('[data-testid=quoted-suggestion]'))])
  check('suggested: a press puts what is suggested in the field, with the caret after it, and it is offered no more', JSON.stringify(taken) === JSON.stringify(['A suggestion', true, 12, false]), JSON.stringify(taken))
  await page.$eval(part('suggested', 'answer'), (field) => field.select())
  await page.keyboard.press('Backspace')
  await settle()
  check('suggested: emptied, the field has it at its end again', Boolean(await page.$(part('suggested', 'suggestion'))), 'it is not there')
  for (const at of [1, 2]) await press(part('files', 'file', at))
  await press(part('files', 'remove', 4))
  await page.focus(part('files', 'remove', 3))
  await page.keyboard.press('Enter')
  check('files: a text opens in the reader and a picture in the viewer, and the cross says which it takes out, and whether by a key', (await said('files')) === 'read a-file.md | view a-map.png | remove 4 | remove 3 by a key', await said('files'))
  const [lost, named] = [await page.$eval(part('files', 'file', 3), (link) => [Boolean(link.querySelector('img')), Boolean(link.querySelector('[data-slot=picture-lost]'))]), await page.$$eval(`${state('quoted-item-gone')} [data-testid=quoted]`, (all) => all.map((each) => [Boolean(each.querySelector('a')), each.querySelector('[data-testid=quoted-file-named] bdi').getBoundingClientRect().height < 20]))]
  check('files: a picture that cannot be loaded has a file\'s mark in its place; and one that is gone is no link, its name on one line', JSON.stringify([lost, named]) === JSON.stringify([[false, true], [[false, true], [false, true]]]), JSON.stringify([lost, named]))

  // The kit's ring on each control but the field, which the line inside the
  // pane's edge rings, from the pixels, since what it is on is let through.
  const rings = []
  for (const [name, handle] of [['suggested', 'suggestion'], ['files', 'file'], ['files', 'remove'], ...(isCut ? [['long', 'words']] : [])]) {
    await page.focus(part(name, handle))
    await page.keyboard.press('Shift')
    await settle()
    const ring = { ...(await ringSeen(page)), at: await page.evaluate(() => document.activeElement.dataset.testid) }
    if (ring.at !== `quoted-${handle}` || ring.drawn !== 'the theme\'s' || !(ring.ratio >= 3)) rings.push(`${handle}: ${JSON.stringify(ring)}`)
  }
  check('each of its controls, focused by a key, draws the theme\'s ring of 3, 3 to 1 against what it is on', rings.length === 0, rings.join(' | '))
  await page.evaluate(() => document.activeElement.blur())

  // How it is heard.
  const heard = await page.accessibility.snapshot({ root: await page.$(state('quoted-item-files')), interestingOnly: false })
  const groups = of(heard, 'group').map((group) => [group.name, ...['textbox', 'link', 'button'].flatMap((role) => of(group, role).map(({ name }) => `${role} ${name.replace(/[\u2068\u2069]/g, '')}`))])
  check('files: each is heard as a group of its question\'s name, with its field by the same, its file, its cross and what is suggested by whose it is', JSON.stringify(groups.slice(0, 2)) === JSON.stringify([['A question?', 'textbox A question?', 'link Open a-file.md', 'button Remove A question?', 'button Somebody suggests: A suggestion'], ['A question?', 'textbox A question?', 'link Open a-map.png', 'button Remove A question?', 'button Somebody suggests: A suggestion']]), JSON.stringify(groups))

  if (mode.viewport.hasTouch) {
    const past = await atWidths(kit, async (width) => {
      const found = []
      for (const each of STATES) found.push(...(await page.$eval(state(each), itemsLook)).map((problem) => `${each} at ${width}: ${problem}`))
      return [...found, ...await page.$eval(kit.section, (root) => [...window.e2e.pastTheSide(root.querySelectorAll('*')), ...window.e2e.controls(root).problems])]
    })
    check(`at ${WIDTHS.join(', ')} it stands so, with every control 44 by 44 and nothing past the side`, past.length === 0, past.join(' | '))
    await page.evaluate(() => (document.documentElement.style.fontSize = '200%'))
    const large = await atWidths(kit, async () => page.$eval(kit.section, (root) => [...window.e2e.pastTheSide(root.querySelectorAll('*')), ...window.e2e.controls(root).problems]))
    await page.evaluate(() => (document.documentElement.style.fontSize = ''))
    await settle()
    check('and in text of 200% with nothing past the side', large.length === 0, large.join(' | '))
  }
}

// The nodes of one role in a part of the accessibility tree, in their order.
const of = (node, role) => [...(node?.role === role ? [node] : []), ...(node?.children ?? []).flatMap((child) => of(child, role))]

// Runs in the page, on a state: each thing quoted, by the boxes drawn.
function itemsLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.5
  for (const [at, item] of [...root.querySelectorAll('[data-testid=quoted]')].entries()) {
    const said = (what) => problems.push(`${at + 1}: ${what}`)
    const get = (handle) => item.querySelector(`[data-testid=quoted-${handle}]`)
    const [box, words, cross] = [item, get('words'), get('remove')].map((each) => each.getBoundingClientRect())
    const text = item.querySelector('blockquote bdi')
    const rule = getComputedStyle(item.querySelector('blockquote'))
    const style = getComputedStyle(text)
    if (rule.borderLeftWidth !== '3px' || rule.borderLeftColor !== colour('primary-text')) said(`its rule ${rule.borderLeftWidth} ${rule.borderLeftColor}`)
    if (style.fontSize !== themed('font-size', '--text-sm') || style.fontWeight !== '500' || style.color !== colour('foreground')) said(`its words ${style.fontSize} ${style.fontWeight} ${style.color}`)
    if (!near(item.querySelector('blockquote').getBoundingClientRect().left, box.left + 16)) said(`its rule ${item.querySelector('blockquote').getBoundingClientRect().left - box.left} in`)
    if (text.getBoundingClientRect().height > parseFloat(style.lineHeight) * 2 + 0.5) said(`its words ${text.getBoundingClientRect().height} tall`)
    if (!near(cross.width, 44) || !near(cross.height, 44) || !near(cross.right, box.right - 4) || words.right > cross.left) said(`its cross ${cross.width} by ${cross.height}, ${box.right - cross.right} from its end`)
    const file = get('file')?.getBoundingClientRect()
    if (file && (!near(file.width, 44) || !near(file.height, 44) || !near(file.right, cross.left) || !near(file.top, cross.top))) said(`its file ${file.width} by ${file.height}, ${cross.left - file.right} before its cross`)
    const [field, suggestion] = ['answer', 'suggestion'].map((handle) => get(handle)?.getBoundingClientRect())
    if (!field) continue
    if (!near(field.left, box.left) || field.height < 43.5) said(`its field from ${field.left - box.left}, ${field.height} tall`)
    if (file && field.top + 12 < file.bottom - 8) said(`its field's words over its file`)
    if (!suggestion) {
      if (!near(field.right, box.right)) said(`its field to ${box.right - field.right} from its end`)
      continue
    }
    const isBeside = suggestion.top < field.bottom - 1
    if (!near(suggestion.right, box.right - 4) || suggestion.left < box.left + 4 || (isBeside ? field.right > suggestion.left + 0.5 : suggestion.top < field.bottom - 0.5)) said(`what is suggested from ${suggestion.left - box.left} to ${box.right - suggestion.right} from its end, ${isBeside ? 'beside' : 'under'} a field to ${field.right - box.left}`)
  }
  return problems
}
