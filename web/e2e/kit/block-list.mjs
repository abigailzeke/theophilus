// The kit's block of a list, kit/pages/block-list.vue, driven by e2e/kit.mjs
// in each of its modes: its rows' room, their hairlines and their words, by
// block-look.mjs; the order of a row's lines, 2 apart; the place of a
// picture, with it and without; the mark of how an item stands, and its room
// in a row with none; a list in
// short, in rows of one height; a list shown in part, and what a press on the row under it says; and the list as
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
  for (const each of ['block-list-titles', 'block-list-facts', 'block-list-notes', 'block-list-pictures', 'block-list-tones', 'block-list-part', 'block-list-long']) {
    const problems = [...await page.$eval(state(each), blocksLook), ...await page.$eval(state(each), wordsLook), ...await page.$eval(state(each), rowsLook)]
    check(`${each}: each row the card's width and 44 tall at the least, padded 12 above and below and split from the next by a hairline as wide as its words may be, its title over its note in the text's colour and its facts in grey, 2 apart`, problems.length === 0, problems.join(' | '))
  }
  const pictures = await page.$eval(state('block-list-pictures'), picturesLook)
  check('block-list-pictures: a picture 40 square at its row\'s start, cut to fill it, its corners small, its words 12 after it; its place the same, the muted ground alone, where it cannot be loaded; and none in a row without one', pictures.length === 0, pictures.join(' | '))
  const tones = await page.$eval(state('block-list-tones'), tonesLook)
  check('block-list-tones: how an item stands as a mark of 16 at its row\'s start, level with its title, in its tone, each of its own shape, its words 12 after it; and none in a row without one, whose words start where the others do', tones.length === 0, tones.join(' | '))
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
