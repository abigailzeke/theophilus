// Settings' own look, read in the page against the theme's tokens through
// window.e2e, for the drives that reach Settings: passed to page.evaluate,
// it returns what differs from A's drawing as lines, empty when nothing
// does. A kit part's look is read by the kit's own readers, in
// e2e/kit/controls.mjs and e2e/kit/display.mjs, and a pill's face by
// e2e/messages-look.mjs's faceLook.

// Settings as it stands, at rest:
// - its title, 2xl, 3xl on a wide screen with a fine pointer;
// - each section's heading, xl and semibold, its line in grey 4 under it,
//   and 40 between one section and the next;
// - each card, the surface edged all round by a hairline at A's corner, its
//   groups padded 20 by 16, 24 at the sides from md on and 24 above and
//   below with a fine pointer alone, and split by hairlines; Connections,
//   which draws its own groups, is read by its own drives;
// - the groups' headings in the base size, semibold;
// - Appearance's pill edged in the control's edge, the chosen segment in
//   her green with its words light, the others bare.

export function settingsLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const step = parseFloat(themed('width', '--spacing'))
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
    want(`${section.id}'s heading`, words(section.querySelector('h2')), [themed('font-size', '--text-xl'), '600', colour('foreground')])
    const line = section.querySelector('[data-testid=settings-section-says]')
    want(`${section.id}'s line`, [...words(line), Math.round(line.getBoundingClientRect().top - section.querySelector('h2').getBoundingClientRect().bottom)], [themed('font-size', '--text-sm'), '400', colour('muted-foreground'), step])
    if (at) want(`the room above ${section.id}`, Math.round(section.getBoundingClientRect().top - sections[at - 1].getBoundingClientRect().bottom), 10 * step)
  })

  const hairline = `1px solid ${colour('border-subtle')}`
  for (const card of document.querySelectorAll('[data-testid=settings-panel] [data-slot=card]')) {
    const where = card.closest('section').id
    const style = getComputedStyle(card)
    want(`${where}'s card`, [style.backgroundColor, ...['Top', 'Right', 'Bottom', 'Left'].map((side) => edge(style, side)), style.borderTopLeftRadius], [colour('card'), hairline, hairline, hairline, hairline, themed('border-top-left-radius', '--radius-card')])
    // Settings' own groups: Connections draws its own, and holds them.
    const groups = [...card.children].filter((group) => !group.matches('[data-testid=connections-group]'))
    groups.forEach((group, at) => {
      const each = getComputedStyle(group)
      const closed = group.nextElementSibling !== null
      want(`${where}'s group ${at + 1}, its room`, [each.paddingTop, each.paddingRight, each.paddingBottom, each.paddingLeft], [px(fine ? 6 : 5), px(md ? 6 : 4), px(fine ? 6 : 5), px(md ? 6 : 4)])
      want(`${where}'s group ${at + 1}, closed`, closed ? edge(each, 'Bottom') : each.borderBottomWidth, closed ? hairline : '0px')
    })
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
      want(`the segment ${segment.textContent.trim()}, ${chosen ? 'chosen' : 'not chosen'}`, [style.backgroundColor, style.color, height >= 44], chosen ? [colour('primary'), colour('primary-foreground'), true] : ['rgba(0, 0, 0, 0)', colour('foreground'), true])
    }
  }

  return problems
}
