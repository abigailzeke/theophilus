// What the look tool records of a page. snapshot() and ruleList() run in
// the page, and so hold every helper they use. The rest runs here, and
// cuts from the addresses in a record or a rule list what differs between
// two captures of one build for no reason a user could see.

// The document as it stands. Each element: its attributes; a form
// control's live value and checked state; whether it holds the focus; its
// computed style, every standard property, as one list of values in the
// order of `properties`; its box, as x, y, width and height; and the same
// style for each of its pseudo-elements that is drawn: ::before and
// ::after where they are generated, ::placeholder where it has one,
// ::marker where it is a list item, and ::backdrop where it is in the top
// layer. Each text node: its text. Comments and empty text nodes, which
// draw nothing, are left out, and so are custom properties, which draw
// nothing of themselves.
export function snapshot() {
  const properties = [...getComputedStyle(document.documentElement)].filter((name) => !name.startsWith('--'))
  const margins = properties.flatMap((name, index) => (name.startsWith('margin-') ? [index] : []))
  const read = (style) => properties.map((name) => style.getPropertyValue(name))
  const focused = document.activeElement

  // A margin whose computed value is auto is recorded as auto, not as the
  // length it came to: Chrome now and then reports a length left from an
  // earlier layout for it, and the element's box says where it stands.
  function marginsAsAuto(node, values) {
    const computed = node.computedStyleMap()
    for (const index of margins) if (computed.get(properties[index])?.toString() === 'auto') values[index] = 'auto'
    return values
  }

  function pseudoStyles(node, style) {
    const found = {}
    for (const pseudo of ['::before', '::after']) {
      const own = getComputedStyle(node, pseudo)
      if (own.content !== 'none' && own.content !== 'normal') found[pseudo] = read(own)
    }
    if (node.hasAttribute('placeholder')) found['::placeholder'] = read(getComputedStyle(node, '::placeholder'))
    if (style.display === 'list-item') found['::marker'] = read(getComputedStyle(node, '::marker'))
    if (node.matches(':modal, :popover-open')) found['::backdrop'] = read(getComputedStyle(node, '::backdrop'))
    return found
  }

  function element(node) {
    const box = node.getBoundingClientRect()
    const style = getComputedStyle(node)
    const record = {
      tag: node.localName,
      attributes: Object.fromEntries([...node.attributes].map((attribute) => [attribute.name, attribute.value])),
      style: marginsAsAuto(node, read(style)),
      box: [box.x, box.y, box.width, box.height],
    }
    if (node.matches('input, textarea, select')) record.value = node.value
    if (node.matches('input[type=checkbox], input[type=radio]')) record.checked = node.checked
    if (node === focused) record.focus = true
    const pseudo = pseudoStyles(node, style)
    if (Object.keys(pseudo).length) record.pseudo = pseudo
    record.children = [...node.childNodes].map(child).filter(Boolean)
    return record
  }

  function child(node) {
    if (node.nodeType === Node.ELEMENT_NODE) return element(node)
    if (node.nodeType === Node.TEXT_NODE && node.data !== '') return { text: node.data }
    return null
  }

  return { properties, document: element(document.documentElement) }
}

// The page's stylesheets as one ordered list of rules: each with its
// selector (a keyframe's key, or an at-rule's prelude), its declarations
// as [property, value] pairs, value with any !important, and the at-rules
// round it, outermost first. A rule that only holds others is not listed
// itself. An at-rule that holds no style and no rules, such as @property,
// is listed with the declarations its text gives; a statement such as
// @import or @layer a, b is listed whole, with none.
export function ruleList() {
  function declarations(text) {
    const found = []
    let depth = 0
    let quote = null
    let start = 0
    for (let at = 0; at <= text.length; at += 1) {
      const char = text[at]
      if (quote) {
        if (char === '\\') at += 1
        else if (char === quote) quote = null
      } else if (char === '"' || char === "'") quote = char
      else if (char === '(') depth += 1
      else if (char === ')') depth -= 1
      else if ((char === ';' && depth === 0) || at === text.length) {
        const part = text.slice(start, at).trim()
        if (part) {
          const colon = part.indexOf(':')
          found.push([part.slice(0, colon).trim(), part.slice(colon + 1).trim()])
        }
        start = at + 1
      }
    }
    return found
  }

  function head(rule) {
    if (rule.selectorText !== undefined) return rule.selectorText
    if (rule.keyText !== undefined) return rule.keyText
    const open = rule.cssText.indexOf('{')
    return open < 0 ? rule.cssText : rule.cssText.slice(0, open).trim()
  }

  function declared(rule) {
    if (rule.style) return declarations(rule.style.cssText)
    const open = rule.cssText.indexOf('{')
    return open < 0 ? [] : declarations(rule.cssText.slice(open + 1, rule.cssText.lastIndexOf('}')))
  }

  function walk(rules, around) {
    return [...rules].flatMap((rule) => {
      const selector = head(rule)
      const own = rule.style || !rule.cssRules ? [{ around, selector, declarations: declared(rule) }] : []
      const held = rule.cssRules ? walk(rule.cssRules, [...around, selector]) : []
      return [...own, ...held]
    })
  }

  return [...document.styleSheets].flatMap((sheet) => walk(sheet.cssRules, []))
}

// Vite names each file it builds into the App's assets folder with a hash
// of its content, which changes with any change to the code, seen or not:
// `index-CvbrG1Wc.css`. Each such name, from `files`, the folder's
// listing, mapped to the name without its hash; but two that would come to
// one name keep their hashes, since without them they could not be told
// apart.
const HASHED = /^(.+)-[\w-]{8}(\.\w+)$/

export function unhashedNames(files) {
  const plain = new Map(files.flatMap((file) => (HASHED.test(file) ? [[file, file.replace(HASHED, '$1$2')]] : [])))
  const counts = new Map()
  for (const name of plain.values()) counts.set(name, (counts.get(name) ?? 0) + 1)
  return new Map([...plain].filter(([, name]) => counts.get(name) === 1))
}

// A function that cuts from a text what its addresses hold that differs
// between two captures of one build: the stub's `origin`, since every
// state is served by a stub of its own on a port of its own, and the hash
// of each built file's name in `unhashed`, where the App's own path to it,
// /assets/, begins the address.
export function addressCutter(origin, unhashed) {
  const builtFile = /(?<![\w.:/-])\/assets\/([^\s"'()?#,]+)/g
  return (text) => text.replaceAll(origin, '').replace(builtFile, (whole, file) => (unhashed.has(file) ? `/assets/${unhashed.get(file)}` : whole))
}

// The record with each text, each attribute, each control's value and
// each computed style, its pseudo-elements' included, passed through `cut`.
export function cutRecordAddresses(record, cut) {
  const each = (node) => {
    if (!node.tag) {
      node.text = cut(node.text)
      return
    }
    for (const [name, value] of Object.entries(node.attributes)) node.attributes[name] = cut(value)
    if (node.value !== undefined) node.value = cut(node.value)
    node.style = node.style.map(cut)
    for (const [pseudo, style] of Object.entries(node.pseudo ?? {})) node.pseudo[pseudo] = style.map(cut)
    node.children.forEach(each)
  }
  each(record.document)
  return record
}

// The rule list with each selector and each declared value passed through
// `cut`.
export function cutRuleAddresses(rules, cut) {
  return rules.map((rule) => ({ ...rule, selector: cut(rule.selector), declarations: rule.declarations.map(([name, value]) => [name, cut(value)]) }))
}
