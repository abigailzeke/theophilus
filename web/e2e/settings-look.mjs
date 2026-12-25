// Settings' own look, read in the page against the theme's tokens through
// window.e2e, for the drives that reach Settings: passed to page.evaluate,
// it returns what differs from A's drawing as lines, empty when nothing
// does. A kit part's look is read by the kit's own readers, in
// e2e/kit/controls.mjs and e2e/kit/display.mjs, and a pill's face by
// e2e/messages-look.mjs's faceLook.

// Settings as it stands, every section open, at rest:
// - its title, 2xl, 3xl on a wide screen with a fine pointer;
// - each section a card, 12 between one and the next, its head read by the
//   kit's own drive; the surface edged all round by a hairline at A's
//   corner, its groups padded 20 by 16, 24 at the sides from md on and 24
//   above and below with a fine pointer alone, and split by hairlines;
//   Connections, which draws its own groups, is read by its own drives;
// - the groups' headings in the base size, semibold;
// - Appearance's pill edged in the control's edge, the chosen segment in
//   her green with its words light, the others bare; each segment a target
//   tall and 16 in at its sides, the pill round them by its edge;
// - each model's select a field tall, as wide as its field, and no wider
//   than a form's column from md on;
// - the switches of the pause and of the shell each a row a target tall, or
//   as tall as its words where they wrap, the width of its group;
// - Remove and View log, each a target tall and 20 in at its sides.

export function settingsLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const step = parseFloat(themed('width', '--spacing'))
  const target = themed('height', '--spacing-target')
  const px = (steps) => `${steps * step}px`
  const md = matchMedia('(min-width: 48rem)').matches
  const fine = matchMedia('(min-width: 48rem) and (pointer: fine)').matches
  const edge = (style, side = 'Top') => `${style[`border${side}Width`]} ${style[`border${side}Style`]} ${style[`border${side}Color`]}`
  const words = (element) => {
    const style = getComputedStyle(element)
    return [style.fontSize, style.fontWeight, style.color]
  }

  want('the title', words(document.getElementById('settings-title')), [themed('font-size', fine ? '--text-3xl' : '--text-2xl'), '600', colour('foreground')])

  const sections = [...document.querySelectorAll('[data-testid=settings-section]')]
  sections.forEach((section, at) => {
    if (section.querySelector('[data-slot=collapsible-content]').hasAttribute('hidden')) problems.push(`${section.id} is closed`)
    if (at) want(`the room above ${section.id}`, Math.round(section.getBoundingClientRect().top - sections[at - 1].getBoundingClientRect().bottom), 3 * step)
  })

  const hairline = `1px solid ${colour('border-subtle')}`
  for (const card of sections) {
    const where = card.id
    const style = getComputedStyle(card)
    want(`${where}'s card`, [style.backgroundColor, ...['Top', 'Right', 'Bottom', 'Left'].map((side) => edge(style, side)), style.borderTopLeftRadius], [colour('card'), hairline, hairline, hairline, hairline, themed('border-top-left-radius', '--radius-card')])
    // Settings' own groups: Connections draws its own, and holds them.
    const groups = [...card.querySelector('[data-slot=collapsible-content] > div').children].filter((group) => !group.matches('[data-testid=connections-group]'))
    want(`${where}, that it holds groups`, groups.length > 0, true)
    groups.forEach((group, at) => {
      const each = getComputedStyle(group)
      const closed = group.nextElementSibling !== null
      want(`${where}'s group ${at + 1}, its room`, [each.paddingTop, each.paddingRight, each.paddingBottom, each.paddingLeft], [px(fine ? 6 : 5), px(md ? 6 : 4), px(fine ? 6 : 5), px(md ? 6 : 4)])
      want(`${where}'s group ${at + 1}, closed`, closed ? edge(each, 'Bottom') : each.borderBottomWidth, closed ? hairline : '0px')
    })
    // Connections stands in the card by its own groups, with no room round
    // them twice: what each holds begins where the group before it begins.
    const begins = (group) => Math.round(group.getBoundingClientRect().left + parseFloat(getComputedStyle(group).paddingLeft))
    const connections = card.querySelector('[data-testid=connections-group]')
    if (connections) {
      const parts = [...connections.querySelectorAll(':scope > [data-slot=card-content]')]
      want(`${where}'s Connections, its parts each in line with the group before`, [parts.length > 0, ...parts.map(begins)], [true, ...parts.map(() => begins(groups.at(-1)))])
    }
  }

  for (const heading of document.querySelectorAll('#settings-models, #settings-permissions, [data-testid=settings-permissions] h4')) {
    want(`the heading "${heading.textContent.trim()}"`, words(heading), [themed('font-size', '--text-base'), '600', colour('foreground')])
  }

  const pill = document.querySelector('[data-testid=appearance]')
  if (pill) {
    want("Appearance's pill", [edge(getComputedStyle(pill)), getComputedStyle(pill).backgroundColor], [`1px solid ${colour('input')}`, colour('card')])
    for (const segment of pill.querySelectorAll('[role=radio]')) {
      const style = getComputedStyle(segment)
      const chosen = segment.getAttribute('aria-checked') === 'true'
      const height = segment.getBoundingClientRect().height
      want(`the segment ${segment.textContent.trim()}, ${chosen ? 'chosen' : 'not chosen'}`, [style.backgroundColor, style.color, `${height}px`, style.paddingLeft, style.paddingRight], chosen ? [colour('primary'), colour('primary-foreground'), target, px(4), px(4)] : ['rgba(0, 0, 0, 0)', colour('foreground'), target, px(4), px(4)])
    }
    const segments = [...pill.querySelectorAll('[role=radio]')].map((segment) => segment.getBoundingClientRect())
    const box = pill.getBoundingClientRect()
    want("Appearance's pill round its segments, on one row", [Math.round(box.width), Math.round(box.height)], [Math.round(segments.reduce((sum, each) => sum + each.width, 0) + 2), Math.round(segments[0].height + 2)])
  }

  for (const select of document.querySelectorAll('[data-testid=model-row] select')) {
    const field = select.closest('[data-testid=model-row]').getBoundingClientRect().width
    const widest = md ? parseFloat(themed('width', '--container-column-form')) : field
    want(`${select.id}'s size`, [Math.round(select.getBoundingClientRect().width), select.getBoundingClientRect().height], [Math.round(Math.min(field, widest)), parseFloat(themed('height', '--spacing-field'))])
  }

  for (const row of document.querySelectorAll('#paced-bubbles, [data-testid=every-shell-command]')) {
    const group = row.closest('[data-slot=card-content]')
    const { paddingLeft, paddingRight } = getComputedStyle(group)
    const room = group.getBoundingClientRect().width - parseFloat(paddingLeft) - parseFloat(paddingRight)
    const words = row.querySelector('[data-slot=switch-label]').getBoundingClientRect().height
    want(`the size of the switch "${row.querySelector('[data-slot=switch-label]').textContent.trim()}"`, [Math.round(row.getBoundingClientRect().width), row.getBoundingClientRect().height], [Math.round(room), Math.max(parseFloat(target), words)])
  }

  for (const pill of document.querySelectorAll('[data-testid=grant-remove], #open-log')) {
    const style = getComputedStyle(pill)
    want(`${pill.id || 'Remove'}'s size`, [`${pill.getBoundingClientRect().height}px`, style.paddingLeft, style.paddingRight], [target, px(5), px(5)])
  }
  return problems
}
