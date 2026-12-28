// The kit's block of a list, kit/pages/block-list.vue, driven by e2e/kit.mjs
// in each of its modes: its rows' room, their hairlines and their words, by
// block-look.mjs; the order of a row's lines, 2 apart; the place of a
// picture, with it and without; the mark of how an item stands, and its room
// in a row with none; rows that lead somewhere, one that is lost and one with a
// sentence under it: what each has at its start and its end, what a press
// anywhere on one says, its shade and its ring, and that the focus stays on its
// item as another comes above it; a list in short, in rows of one height; a list
// shown in part, and what a press on the row under it says; and the list as
// Chrome's accessibility tree has it.
import { fileURLToPath } from 'node:url'
import { blocksLook, moreLook, rowRing, shortLook, wordsLook } from './block-look.mjs'

export const fixtures = {
  files: {
    '/api/outputs/block-picture.svg': { type: 'image/svg+xml', path: fileURLToPath(new URL('./block-picture.svg', import.meta.url)) },
  },
}

export default async function blockList(kit) {
  const { page, check, state, press, tabTo, settle } = kit
  for (const each of ['block-list-titles', 'block-list-facts', 'block-list-notes', 'block-list-pictures', 'block-list-tones', 'block-list-files', 'block-list-part', 'block-list-long']) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook), ...await page.$eval(state(each), rowsLook)]
    check(`${each}: each row the card's width and 44 tall at the least, padded 12 above and below and split from the next by a hairline as wide as its words may be, its title over its note in the text's colour and its facts in grey, 2 apart`, problems.length === 0, problems.join(' | '))
  }
  const pictures = await page.$eval(state('block-list-pictures'), picturesLook)
  check('block-list-pictures: a picture 40 square at its row\'s start, cut to fill it, its corners small, its words 12 after it; its place the same, the muted ground alone, where it cannot be loaded; and none in a row without one', pictures.length === 0, pictures.join(' | '))
  const tones = await page.$eval(state('block-list-tones'), tonesLook)
  check('block-list-tones: how an item stands as a mark of 16 at its row\'s start, level with its title, in its tone, each of its own shape, its words 12 after it; and none in a row without one, whose words start where the others do', tones.length === 0, tones.join(' | '))
  await filesHeld(kit)
  const inShort = state('block-list-short')
  const short = [...await page.$eval(inShort, blocksLook, true), ...await page.$eval(inShort, wordsLook, true), ...await page.$eval(inShort, shortLook, { first: '[data-slot=item-title] bdi', under: '[data-slot=item-text], [data-slot=item-description]' })]
  check('block-list-short: rows of one height, whatever each holds, each title in as many whole lines as its row has room for over one line of its note, or else of its facts, in grey', short.length === 0, short.join(' | '))
  const kept = JSON.stringify(await page.accessibility.snapshot({ root: await page.$(inShort), interestingOnly: false }))
  check('block-list-short: the facts that a note stands in place of are heard', kept.includes('Its facts') && kept.includes('Its note'), kept.slice(0, 400))
  const more = `${state('block-list-part')} [data-slot=block-more]`
  const [counts, rowsShown] = [await page.$eval(more, moreLook), await page.$$eval(`${state('block-list-part')} li`, (rows) => rows.length)]
  await press(more)
  const pressed = await page.$eval(state('block-list-part'), (root) => root.dataset.more)
  check('block-list-part: two of its three, and under them a row that says how many more, whose press is said once', counts.length === 0 && rowsShown === 2 && pressed === '1' && await page.$$eval(`${state('block-list-part')} li`, (rows) => rows.length) === 2, JSON.stringify({ counts, rowsShown, pressed }))
  await tabTo(more)
  await settle()
  const ring = await page.$eval(more, rowRing)
  check('block-list-part: that row, focused by the keyboard, has the theme\'s ring inside its own edge', ring.length === 0, ring.join(' | '))
  await page.evaluate(() => document.activeElement?.blur())
  const named = JSON.stringify(await page.accessibility.snapshot({ root: await page.$(`${state('block-list-pictures')} [data-slot=block-list]`), interestingOnly: false }))
  check('block-list-pictures: no picture is in the accessibility tree', !/"role":"(image|img|graphics-[a-z]+)"/i.test(named) && named.includes('Another thing'), named.slice(0, 400))
  const list = await page.accessibility.snapshot({ root: await page.$(`${state('block-list-facts')} [data-slot=block-list] > [role=list]`), interestingOnly: false })
  const items = list?.children?.filter((child) => child.role === 'listitem').length
  check('block-list-facts: a list of three items', list?.role === 'list' && items === 3, JSON.stringify({ role: list?.role, items }))
}

// The rows that lead somewhere, and those that do not.
async function filesHeld({ page, mode, check, state, press, tabTo, settle }) {
  const files = state('block-list-files')
  const row = (at) => `${files} li:nth-child(${at})`
  const look = await page.$eval(files, filesLook)
  check('block-list-files: a picture, or an icon of 20 in the middle of a square as large, dashed where an item is lost, at each row\'s start, its words 12 after it; an arrow at the end of each that leads somewhere, over which its link is the whole of the row, and none on one that is lost; and a sentence of its own under a row, from its start, no part of the link', look.length === 0, look.join(' | '))
  const missed = await page.$$eval(`${files} a`, (links) => links.flatMap((link) => {
    const box = link.getBoundingClientRect()
    link.scrollIntoView({ block: 'center' })
    const now = link.getBoundingClientRect()
    return [[2, 2], [box.width - 2, 2], [2, box.height - 2], [box.width - 2, box.height - 2], [box.width + 6, box.height / 2]].filter(([x, y]) => document.elementFromPoint(now.left + x, now.top + y)?.closest('a') !== link).map(([x, y]) => `${link.textContent.slice(0, 12)} at ${x}, ${y}`)
  }))
  for (const at of [`${row(1)} [data-slot=picture]`, `${row(2)} [data-slot=item-text]`, `${row(3)} [data-slot=item-title]`, `${row(4)} [data-slot=block-arrow]`, `${row(4)} [data-slot=field-error]`]) await press(at)
  const said = await page.$eval(files, (root) => root.dataset.said)
  check('block-list-files: a press anywhere on a row that leads somewhere says that a pointer came down on it and that it was pressed; one on a row that is lost, or on the sentence under a row, says nothing', missed.length === 0 && said === 'ready first, open first, ready second, open second, ready fourth, open fourth', JSON.stringify({ missed, said }))
  if (!mode.viewport.hasTouch) {
    await page.$eval(row(1), (element) => element.scrollIntoView({ block: 'center' }))
    const shades = []
    const shade = async (at) => {
      await page.hover(`${row(at)} [data-slot=item-title]`)
      await settle()
      shades.push(await page.$eval(`${row(at)} [data-slot=item-link]`, (link) => getComputedStyle(link, '::after').backgroundColor))
    }
    for (const at of [1, 3]) await shade(at)
    await page.hover(`${row(1)} [data-slot=item-title]`)
    await page.mouse.down()
    await settle()
    shades.push(await page.$eval(`${row(1)} [data-slot=item-link]`, (link) => getComputedStyle(link, '::after').backgroundColor))
    // It ends off the row, so that it presses nothing.
    await page.mouse.move(0, 0)
    await page.mouse.up()
    const [accent, pressed] = await page.evaluate(() => [window.e2e.colour('accent'), window.e2e.colour('pressed')])
    check('block-list-files: the whole of a row that leads somewhere is shaded under the pointer and darker under a press, and one that is lost is not', JSON.stringify(shades) === JSON.stringify([accent, 'rgba(0, 0, 0, 0)', pressed]), JSON.stringify({ shades, accent, pressed }))
  }
  await tabTo(`${row(1)} a`)
  await settle()
  const ring = await page.$eval(`${row(1)} a`, rowRing)
  check('block-list-files: a row that leads somewhere, focused by the keyboard, draws the theme\'s ring of 3 round the whole row, inside its own edge, 3 to 1 against what is behind it', ring.length === 0, ring.join(' | '))
  await page.$eval(files, (root) => root.dispatchEvent(new CustomEvent('kit-come')))
  await settle()
  const held = await page.$eval(files, (root) => [root.querySelectorAll('li').length, root.querySelector('li:nth-child(2) a') === document.activeElement])
  check('block-list-files: as a new item comes above it the focus stays on the one it was on', JSON.stringify(held) === JSON.stringify([6, true]), JSON.stringify(held))
  await page.evaluate(() => document.activeElement?.blur())
  const tree = await page.accessibility.snapshot({ root: await page.$(`${files} [data-slot=block-list]`), interestingOnly: false })
  const links = namesOf(tree, 'link').slice(0, 4)
  check('block-list-files: each that leads somewhere is heard as a link, by its words alone, and one that is lost as words', JSON.stringify(links) === JSON.stringify(['The new Its facts', 'The first Its facts', 'The second Its note Its facts', 'The fourth Its facts']) && !/"role":"(image|img|graphics-[a-z]+)"/i.test(JSON.stringify(tree)), JSON.stringify(links))
}

// The names of the nodes of one role in a part of the accessibility tree.
const namesOf = (node, role) => [...(node?.role === role ? [node.name.replace(/\s+/g, ' ').trim()] : []), ...(node?.children ?? []).flatMap((child) => namesOf(child, role))]

// Runs in the page, on the list whose rows lead somewhere, but for the third,
// which is lost, and whose fourth has a sentence under it.
function filesLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.5
  const ink = colour('muted-foreground')
  for (const [at, row] of [...root.querySelectorAll('li')].entries()) {
    const said = (what) => problems.push(`row ${at + 1}: ${what}`)
    const line = row.querySelector('[data-slot=item-link]')
    const isLost = at === 2
    const [box, room] = [line.getBoundingClientRect(), row.getBoundingClientRect()]
    if (line.localName !== (isLost ? 'div' : 'a') || !near(box.left, room.left) || !near(box.right, room.right) || box.height < 63.5) said(`${line.localName}, ${box.width} by ${box.height} in a row of ${room.width}`)
    const square = line.firstElementChild
    const place = square.getBoundingClientRect()
    if (!near(place.width, 40) || !near(place.height, 40) || !near(place.left, box.left) || !near(place.top + 20, box.top + box.height / 2)) said(`its square ${place.width} by ${place.height} from ${place.left - box.left}`)
    if (square.dataset.slot !== (at ? 'block-icon' : 'picture')) said(`begins with ${square.dataset.slot}`)
    if (getComputedStyle(square).borderRadius !== themed('border-radius', '--radius-sm')) said(`its square's corners ${getComputedStyle(square).borderRadius}`)
    if (at) {
      const icon = square.querySelector('svg')
      const drawn = icon.getBoundingClientRect()
      const style = getComputedStyle(square)
      if (!near(drawn.width, 20) || !near(drawn.left + 10, place.left + 20) || !near(drawn.top + 10, place.top + 20) || getComputedStyle(icon).color !== ink) said(`its icon ${drawn.width} wide in ${getComputedStyle(icon).color}`)
      const isDashed = style.borderTopStyle === 'dashed' && style.borderTopWidth === '1px'
      if (isDashed !== isLost || (style.backgroundColor === 'rgba(0, 0, 0, 0)') !== isLost) said(`its square ${style.borderTopStyle} ${style.borderTopWidth} on ${style.backgroundColor}`)
    }
    const words = row.querySelector('[data-slot=item-content]').getBoundingClientRect()
    if (!near(words.left - place.right, 12)) said(`its words ${words.left - place.right} after`)
    const arrow = row.querySelector('[data-slot=block-arrow] svg')
    if (Boolean(arrow) === isLost) said(arrow ? 'has an arrow' : 'has no arrow')
    if (arrow) {
      const mark = arrow.getBoundingClientRect()
      if (!near(mark.width, 20) || !near(box.right - mark.right, 2) || !near(mark.top + 10, box.top + box.height / 2) || getComputedStyle(arrow).color !== ink) said(`its arrow ${mark.width} wide, ${box.right - mark.right} from its end, in ${getComputedStyle(arrow).color}`)
    }
    const sentence = row.querySelector('[data-slot=field-error]')
    if (Boolean(sentence) !== at >= 3) said(sentence ? 'has a sentence' : 'has none')
    if (sentence && (line.contains(sentence) || !near(sentence.getBoundingClientRect().left, room.left) || !near(sentence.getBoundingClientRect().top, box.bottom) || !near(room.top + row.clientHeight - sentence.getBoundingClientRect().bottom, 0))) said(`its sentence from ${sentence.getBoundingClientRect().left - room.left}, ${sentence.getBoundingClientRect().top - box.bottom} below its words`)
  }
  return problems
}

// Runs in the page, on a list's state: each row's height, and its lines in
// their order, each 2 below the one before.
function rowsLook(root) {
  const problems = []
  for (const [at, row] of [...root.querySelectorAll('[data-slot=item-link]')].entries()) {
    const height = row.getBoundingClientRect().height
    if (height < 43.5) problems.push(`row ${at + 1} ${height} tall`)
    const lines = [...row.querySelector('[data-slot=item-content]').children]
    const order = lines.map((line) => line.dataset.slot).join(' ')
    if (!/^item-title( item-text)?( item-description)?$/.test(order)) problems.push(`row ${at + 1} holds ${order}`)
    lines.slice(1).forEach((line, index) => {
      const gap = line.getBoundingClientRect().top - lines[index].getBoundingClientRect().bottom
      if (Math.abs(gap - 2) > 0.5) problems.push(`row ${at + 1}'s ${line.dataset.slot} ${gap} below`)
    })
  }
  return problems
}

// Runs in the page, on the list whose first item has a picture, whose
// second has one that cannot be loaded, and whose third has none: each
// picture's place, and where its row's words begin.
function picturesLook(root) {
  const { colour, themed } = window.e2e
  const problems = []
  const rows = [...root.querySelectorAll('[data-slot=item-link]')]
  const loaded = rows.map((row) => row.querySelector('img')?.naturalWidth ?? null)
  if (!(loaded[0] > 0) || loaded[1] !== null || loaded[2] !== null) problems.push(`its pictures as loaded ${JSON.stringify(loaded)}`)
  for (const [at, row] of rows.entries()) {
    const start = row.getBoundingClientRect().left
    const words = row.querySelector('[data-slot=item-content]').getBoundingClientRect().left
    const place = row.querySelector('[data-slot=picture]')
    if (!place) {
      if (at !== 2) problems.push(`row ${at + 1} has no place for its picture`)
      if (Math.abs(words - start) > 0.5) problems.push(`row ${at + 1}'s words from ${words}, its room from ${start}`)
      continue
    }
    const box = place.getBoundingClientRect()
    const picture = place.querySelector('img')
    const style = getComputedStyle(place)
    if (Math.abs(box.left - start) > 0.5 || Math.abs(box.width - 40) > 0.5 || Math.abs(box.height - 40) > 0.5) problems.push(`row ${at + 1}'s picture ${box.width} by ${box.height} from ${box.left}, its room from ${start}`)
    if (picture && (Math.abs(picture.clientWidth - 40) > 0.5 || Math.abs(picture.clientHeight - 40) > 0.5 || getComputedStyle(picture).objectFit !== 'cover')) problems.push(`the picture ${picture.clientWidth} by ${picture.clientHeight} in its place`)
    if (Math.abs(words - box.right - 12) > 0.5) problems.push(`row ${at + 1}'s words ${words - box.right} after its picture`)
    if (style.borderRadius !== themed('border-radius', '--radius-sm') || style.overflow !== 'hidden' || style.backgroundColor !== colour('muted')) problems.push(`row ${at + 1}'s place ${style.borderRadius} ${style.overflow} ${style.backgroundColor}`)
  }
  return problems
}

// Runs in the page, on the list whose first four items each stand in one of
// the four tones, and whose fifth has no state: the marks, and where each row's
// words begin.
function tonesLook(root) {
  const { colour } = window.e2e
  const problems = []
  const INKS = ['primary-text', 'muted-foreground', 'warning', 'destructive']
  const rows = [...root.querySelectorAll('[data-slot=item-link]')]
  const marks = rows.map((row) => row.querySelector('[data-slot=block-tone]'))
  if (marks[4] !== null || new Set(marks.slice(0, 4).map((mark) => mark?.innerHTML)).size !== 4) problems.push(`marks ${marks.map((mark) => mark?.innerHTML ?? 'none')}`)
  for (const [at, ink] of INKS.entries()) {
    const [mark, row, title, words] = [marks[at], rows[at], rows[at].querySelector('[data-slot=item-title]'), rows[at].querySelector('[data-slot=item-content]')].map((each) => each.getBoundingClientRect())
    if (Math.abs(mark.width - 16) > 0.5 || Math.abs(mark.left - row.left) > 0.5 || Math.abs(mark.top + 8 - title.top - 10) > 1.5 || Math.abs(words.left - mark.right - 12) > 0.5) problems.push(`row ${at + 1}'s mark ${mark.width} wide from ${mark.left - row.left}, ${mark.top - title.top} from its title's top, its words ${words.left - mark.right} after`)
    if (getComputedStyle(marks[at]).color !== colour(ink)) problems.push(`row ${at + 1}'s mark in ${getComputedStyle(marks[at]).color}`)
  }
  const starts = rows.map((row) => row.querySelector('[data-slot=item-content]').getBoundingClientRect().left)
  if (Math.max(...starts) - Math.min(...starts) > 0.5) problems.push(`its rows' words from ${starts.join(', ')}`)
  return problems
}
