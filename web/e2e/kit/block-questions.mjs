// The kit's block of questions, kit/pages/block-questions.vue, driven by
// e2e/kit.mjs in each of its modes: its rows' room and their hairlines, by
// block-look.mjs; a row's words, and the circle at the end of one that can be
// pressed, as it is asked, quoted and answered; a question and what is under
// it whole, however long, or in short, one line under it; that nothing in one
// that takes no reply takes the keyboard; what a press on one that does says,
// anywhere on its row, and its ring; that the focus stays on its question as
// another leaves; and the list as Chrome's accessibility tree has it.
import { fileURLToPath } from 'node:url'
import { blocksLook, moreLook, rowRing, shortLook, wordsLook } from './block-look.mjs'

export const fixtures = {
  files: {
    '/api/outputs/block-picture.svg': { type: 'image/svg+xml', path: fileURLToPath(new URL('./block-picture.svg', import.meta.url)) },
  },
}

// Each state, and how each of its rows stands, `read` for one that takes no
// reply.
const STATES = {
  'block-questions-asks': ['read', 'read', 'read', 'read'],
  'block-questions-bare': ['read'],
  'block-questions-pictures': ['read', 'read', 'read'],
  'block-questions-replies': ['asked', 'asked', 'quoted', 'answered'],
  'block-questions-short': ['asked', 'asked', 'asked', 'asked', 'quoted', 'answered'],
  'block-questions-long': ['read', 'read', 'read', 'asked'],
  'block-questions-long-short': ['asked', 'read'],
}

export default async function blockQuestions(kit) {
  const { page, check, state, press, tabTo, settle } = kit
  for (const [each, stand] of Object.entries(STATES)) {
    const isShort = each.endsWith('-short')
    const problems = [...await page.$eval(state(each), blocksLook, isShort), ...await page.$eval(state(each), wordsLook, isShort), ...await page.$eval(state(each), rowsLook, stand, isShort)]
    check(`${each}: each row the card's width and 44 tall at the least, split from the next by a hairline: its question from the row's start and each line under it in its place, its file's name on one line beside its picture or a file's icon; and at the end of one that takes a reply a circle of 36, whole and ticked where it is quoted, and none where it is answered`, problems.length === 0, problems.join(' | '))
  }
  const suggested = await page.$eval(state('block-questions-asks'), suggestionLook)
  check('block-questions-asks: whose suggestion it is in grey, the suggestion in the text\'s colour, and its stop and its reason in grey, on one line where there is room', suggested.length === 0, suggested.join(' | '))
  const alone = await page.$eval(state('block-questions-asks'), reasonLook)
  check('block-questions-asks: a reason with no suggestion, whose it is and the reason, all of it in grey, on one line where there is room, with the file\'s name under it', alone.length === 0, alone.join(' | '))
  const short = await page.$eval(state('block-questions-short'), (root) => [...root.querySelectorAll('li')].map((row) => [...row.querySelectorAll('p')].map((line) => line.textContent.trim())))
  const inRows = (await Promise.all(['block-questions-short', 'block-questions-long-short'].map((each) => page.$eval(state(each), shortLook, { first: 'h3 bdi', under: 'p' })))).flat()
  check('block-questions-short: rows of one height, whatever each asks, each question in as many whole lines as its row has room for over the line under it', inRows.length === 0, inRows.join(' | '))
  check('block-questions-short: under each question one line alone, of what is suggested or else of its file, or how it stands, and none under one with neither', JSON.stringify(short) === JSON.stringify([['Somebody suggests: A suggestion'], ['Somebody suggests: A suggestion'], ['a-file.md'], [], ['Where it stands'], ['That it is answered']]), JSON.stringify(short))
  const long = [...await page.$eval(state('block-questions-long'), longLook, false), ...await page.$eval(state('block-questions-long-short'), longLook, true)]
  check('block-questions-long: a question as long as a line may be is drawn whole, past three lines on a phone, and nothing under one is cut but its file\'s name; and in short the question is, and the one line there, which end in an ellipsis', long.length === 0, long.join(' | '))
  const controls = await page.$$eval(`${kit.section} [data-slot=block-questions] *`, (all) => all.filter((each) => each.tabIndex >= 0 || getComputedStyle(each).cursor === 'pointer').filter((each) => !each.matches('[data-slot=block-question]:is([data-state=asked], [data-state=quoted]):has([data-slot=block-reply]) h3 > button, [data-slot=block-more]')).map((each) => each.outerHTML.slice(0, 80)))
  check('nothing in a question takes the keyboard or the look of a control but the question itself, where it takes a reply', controls.length === 0, controls.join(' | '))

  // A press anywhere on a row is its question's.
  const replies = state('block-questions-replies')
  const missed = await page.$eval(replies, hits)
  await press(`${replies} li:nth-child(1) [data-slot=block-suggestion]`)
  await press(`${replies} li:nth-child(2) [data-slot=block-reply]`)
  await press(`${replies} li:nth-child(3) h3`)
  await press(`${replies} li:nth-child(4) h3`)
  await press(`${replies} [data-slot=block-more]`)
  const pressed = await page.$eval(replies, (root) => root.dataset.pressed)
  check('block-questions-replies: a press anywhere on a row, its circle and what is under its question among them, says its number, on one that is quoted too, and on one that is answered says nothing; and one on the row that counts the rest says that', missed.length === 0 && pressed === '1 2 3 more', JSON.stringify({ missed, pressed }))
  const more = await page.$eval(`${replies} [data-slot=block-more]`, moreLook)
  check('block-questions-replies: the row that counts the rest, as wide as the rows over it, an arrow at its end', more.length === 0, more.join(' | '))
  const rings = []
  for (const control of ['li:nth-child(1) button', '[data-slot=block-more]']) {
    if (control.startsWith('li')) await tabTo(`${replies} ${control}`)
    else await page.focus(`${replies} ${control}`)
    await settle()
    rings.push(...await page.$eval(`${replies} ${control}`, rowRing))
  }
  check('block-questions-replies: a row\'s control, focused, draws the theme\'s ring of 3 round the whole row, inside its own edge, 3 to 1 against what is behind it', rings.length === 0, rings.join(' | '))

  const leaving = state('block-questions-leaving')
  await page.focus(`${leaving} li:nth-child(2) button`)
  await page.$eval(leaving, (root) => {
    document.activeElement.dataset.held = 'yes'
    root.dispatchEvent(new CustomEvent('kit-leave'))
  })
  await settle()
  const left = await page.$eval(leaving, (root) => [root.querySelectorAll('li').length, root.querySelector('li:nth-child(1) button') === document.activeElement, document.activeElement.dataset.held])
  check('block-questions-leaving: as the first question leaves, the focus stays on the one it was on, the first now', JSON.stringify(left) === JSON.stringify([2, true, 'yes']), JSON.stringify(left))
  await page.evaluate(() => document.activeElement?.blur())

  const list = await page.accessibility.snapshot({ root: await page.$(`${state('block-questions-pictures')} [data-slot=block-questions]`), interestingOnly: false })
  const rows = (parts(list, 'listitem')).map(wordsOf)
  const heard = ['A question? To review: Somebody suggests: A suggestion. Its reason, which is a sentence. a-map.png', 'A question? To review: a-picture.png', 'A question? To comment: a-file.md']
  check('block-questions-pictures: a list of three, each heard as its question, what it asks for, what is suggested and its file\'s name, with no picture and no mark', parts(list, 'list').length === 1 && JSON.stringify(rows) === JSON.stringify(heard) && !/"role":"(image|img|graphics-[a-z]+)"/i.test(JSON.stringify(list)), JSON.stringify(rows))
  const said = await page.accessibility.snapshot({ root: await page.$(replies), interestingOnly: false })
  const buttons = parts(said, 'button').map(({ name, description }) => [name, description?.replace(/\s+/g, ' ').replace(/ \./g, '.').trim() ?? ''])
  check('block-questions-replies: each that takes a reply is heard as a reply to it, and then what is under it or how it stands', JSON.stringify(buttons) === JSON.stringify([['Reply: A question?', 'To answer: Somebody suggests: A suggestion. Its reason, which is a sentence.'], ['Reply: A question?', 'To answer:'], ['Reply: A question?', 'Where it stands'], ['1 more', '']]), JSON.stringify(buttons))
}

// The nodes of one role in a part of the accessibility tree, in their order;
// and the words of one.
const parts = (node, role) => [...(node?.role === role ? [node] : []), ...(node?.children ?? []).flatMap((child) => parts(child, role))]
function wordsOf(node) {
  const words = (each) => (each.role === 'StaticText' ? [each.name.trim()] : (each.children ?? []).flatMap(words))
  return words(node).filter(Boolean).join(' ').replace(/ \./g, '.').replace(/\s+/g, ' ')
}

// Runs in the page, on a state of the block: each row's parts, by the boxes
// drawn, and how each stands.
function rowsLook(root, stand, isShort) {
  const { colour, themed } = window.e2e
  const problems = []
  const near = (found, meant) => Math.abs(found - meant) <= 0.5
  const boxOf = (element) => {
    const range = document.createRange()
    range.selectNodeContents(element)
    return range.getBoundingClientRect()
  }
  const rows = [...root.querySelectorAll('[data-slot=block-question]')]
  if (rows.length !== stand.length) problems.push(`${rows.length} rows`)
  for (const [at, row] of rows.entries()) {
    const said = (what) => problems.push(`row ${at + 1}: ${what}`)
    const box = row.getBoundingClientRect()
    if (box.height < 43.5) said(`${box.height} tall`)
    if (row.dataset.state !== stand[at].replace('read', 'asked')) said(row.dataset.state)
    const question = row.querySelector('h3')
    const words = row.firstElementChild.firstElementChild.getBoundingClientRect()
    if (!near(boxOf(question.querySelector('bdi')).left, box.left) || !near(words.left, box.left)) said(`its question from ${words.left - box.left}`)
    const circle = row.querySelector('[data-slot=block-reply]')
    if (Boolean(circle) !== ['asked', 'quoted'].includes(stand[at])) said(`${circle ? 'a' : 'no'} circle`)
    if (circle) {
      const place = circle.getBoundingClientRect()
      const style = getComputedStyle(circle)
      const [fill, ink] = stand[at] === 'quoted' ? ['primary', 'primary-foreground'] : ['primary-subtle', 'primary-text']
      if (!near(place.width, 36) || !near(place.height, 36) || !near(place.right, box.right) || !near(place.left, words.right + 12)) said(`its circle ${place.width} by ${place.height}, ${box.right - place.right} from its end, ${place.left - words.right} after its words`)
      if (Math.abs(place.top + 18 - (words.top + words.bottom) / 2) > 1) said(`its circle at ${place.top + 18}, its words' middle ${(words.top + words.bottom) / 2}`)
      if (style.backgroundColor !== colour(fill) || style.color !== colour(ink) || circle.getAttribute('aria-hidden') !== 'true') said(`its circle ${style.color} on ${style.backgroundColor}`)
    } else if (!near(words.right, box.right - 12)) said(`its words to ${box.right - words.right} from its end`)
    const heard = row.querySelector('.sr-only')
    if (['quoted', 'answered'].includes(stand[at]) ? heard : heard?.offsetParent !== row) said(`what it asks for is placed by ${heard?.offsetParent?.localName ?? 'nothing'}`)
    // Each line under the question, by its slot, and how far under what is
    // before it.
    const GAPS = { 'block-stands': isShort ? 0 : 4, 'block-line': 0, 'block-suggestion': 4, 'block-reason': 4, 'block-file': 8 }
    const under = [...row.querySelectorAll('p')]
    let above = question.getBoundingClientRect().bottom
    for (const line of under) {
      const place = line.getBoundingClientRect()
      if (!near(place.top - above, GAPS[line.dataset.slot])) said(`${line.dataset.slot} ${place.top - above} under what is before it`)
      above = place.bottom
    }
    if (isShort && under.length > 1) said(`${under.length} lines under it`)
    const file = row.querySelector('[data-slot=block-file]')
    if (!file) continue
    const [mark, name] = [...file.children].map((part) => part.getBoundingClientRect())
    const picture = file.querySelector('[data-slot=picture]')
    const side = picture ? 40 : 16
    if (!near(mark.left, box.left) || !near(mark.width, side) || !near(mark.height, side) || !near(name.left, mark.right + 8) || name.height > 20.5 || Math.abs((name.top + name.bottom - mark.top - mark.bottom) / 2) > 1) said(`its file's mark ${mark.width} by ${mark.height} from ${mark.left - box.left}, its name ${name.left - mark.right} after, ${name.height} tall`)
    if (picture) {
      const style = getComputedStyle(picture)
      if (style.borderRadius !== themed('border-radius', '--radius-sm') || style.overflow !== 'hidden' || style.backgroundColor !== colour('muted')) said(`its picture's place ${style.borderRadius} ${style.overflow} ${style.backgroundColor}`)
    }
  }
  return problems
}

// Runs in the page, on the state whose rows take replies: each place on the
// first row where a press is not its question's.
function hits(root) {
  root.scrollIntoView({ block: 'center' })
  const row = root.querySelector('li')
  const control = row.querySelector('button')
  const box = row.getBoundingClientRect()
  const places = { start: [box.left - 6, box.top + box.height / 2], end: [box.right + 6, box.top + box.height / 2], top: [box.left + 40, box.top + 4], foot: [box.left + 40, box.bottom - 5], middle: [box.left + box.width / 2, box.top + box.height / 2], circle: [box.right - 18, box.top + box.height / 2] }
  return Object.entries(places).filter(([, [x, y]]) => document.elementFromPoint(x, y) !== control).map(([name]) => name)
}

// Runs in the page, on the state whose first question has a suggestion and
// a reason.
function suggestionLook(root) {
  const { colour } = window.e2e
  const problems = []
  const line = root.querySelector('[data-slot=block-suggestion]')
  const [words, why] = line.querySelectorAll('bdi')
  const [ink, grey] = [colour('foreground'), colour('muted-foreground')]
  const found = [line, words, why].map((each) => getComputedStyle(each).color)
  if (JSON.stringify(found) !== JSON.stringify([grey, ink, grey])) problems.push(`in ${found.join(', ')}`)
  const said = line.textContent.trim()
  if (said !== 'Somebody suggests: A suggestion. Its reason, which is a sentence.') problems.push(said)
  if (window.innerWidth > 600 && line.getClientRects()[0].height > 20.5) problems.push(`${line.getClientRects()[0].height} tall`)
  return problems
}

// Runs in the page, on the same state, whose last question has a reason and
// no suggestion.
function reasonLook(root) {
  const { colour } = window.e2e
  const [line, file, ...more] = [...root.querySelectorAll('li')].at(-1).querySelectorAll('p')
  const problems = more.length || !file ? [`${more.length + 1} lines more`] : []
  const grey = colour('muted-foreground')
  const found = [line, ...line.querySelectorAll('bdi')].map((each) => getComputedStyle(each).color)
  if (JSON.stringify(found) !== JSON.stringify([grey, grey])) problems.push(`in ${found.join(', ')}`)
  const said = [line, file].map((each) => each?.textContent.trim())
  if (JSON.stringify(said) !== JSON.stringify(['Somebody says: A reason alone, which is a sentence.', 'a-file.md'])) problems.push(said.join(' | '))
  if (window.innerWidth > 600 && line.getClientRects()[0].height > 20.5) problems.push(`${line.getClientRects()[0].height} tall`)
  return problems
}

// Runs in the page, on a state whose lines are each as long as a line may
// be: whether a question, or what is suggested under one, is cut anywhere,
// by what holds its last word too; that a question has the lines it needs,
// or in short ends in an ellipsis; and that what is on one line alone does.
function longLook(root, isShort) {
  const problems = []
  for (const line of root.querySelectorAll('h3 bdi, [data-slot=block-suggestion], [data-slot=block-reason]')) {
    if (isShort) {
      if (getComputedStyle(line).webkitLineClamp === 'none' || (window.innerWidth < 600 && line.scrollHeight <= line.clientHeight)) problems.push(`not ended: ${line.textContent.trim().slice(0, 40)}`)
      continue
    }
    const range = document.createRange()
    range.selectNodeContents(line)
    const [words, row] = [range.getBoundingClientRect(), line.closest('li').getBoundingClientRect()]
    if (words.bottom > row.bottom + 1 || words.right > row.right + 1 || getComputedStyle(line).webkitLineClamp !== 'none') problems.push(`cut: ${line.textContent.trim().slice(0, 40)}`)
  }
  for (const line of root.querySelectorAll('[data-slot=block-line], [data-slot=block-file] bdi')) {
    const style = getComputedStyle(line)
    if (style.textOverflow !== 'ellipsis' || style.whiteSpace !== 'nowrap' || line.getBoundingClientRect().height > 20.5 || line.scrollWidth <= line.clientWidth) problems.push(`not on one line: ${line.textContent.trim().slice(0, 40)}`)
  }
  if (Boolean(root.querySelector('[data-slot=block-line]')) !== isShort) problems.push('not as it was asked')
  // On a laptop its card is wide enough for fewer.
  for (const question of [...root.querySelectorAll('h3 bdi')].slice(0, 2)) if (!isShort && window.innerWidth < 600 && question.getBoundingClientRect().height < 80) problems.push(`a question ${question.getBoundingClientRect().height} tall`)
  return problems
}
