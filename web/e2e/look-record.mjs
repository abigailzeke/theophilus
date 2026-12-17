// What the look tool records of a page. snapshot() and ruleList() run in
// the page, and so hold every helper they use; normalise() runs here.

// The document as it stands. Each element: its attributes; a form
// control's live value and checked state; whether it holds the focus; its
// computed style, every standard property, as one list of values in the
// order of `properties`; its box, as x, y, width and height; and the same
// style for its ::before and ::after where they are generated, and its
// ::placeholder where it has one. Each text node: its text. Comments and
// empty text nodes, which draw nothing, are left out, and so are custom
// properties, which draw nothing of themselves.
//
// A margin whose computed value is auto is recorded as auto, not as the
// length it came to: Chrome now and then reports a length left from an
// earlier layout for it, and the element's box says where it stands.
export function snapshot() {
  const properties = [...getComputedStyle(document.documentElement)].filter((name) => !name.startsWith('--'))
  const margins = properties.flatMap((name, index) => (name.startsWith('margin-') ? [index] : []))
  const read = (style) => properties.map((name) => style.getPropertyValue(name))
  const readElement = (node) => {
    const values = read(getComputedStyle(node))
    const computed = node.computedStyleMap()
    for (const index of margins) if (computed.get(properties[index])?.toString() === 'auto') values[index] = 'auto'
    return values
  }
  const focused = document.activeElement

  function pseudoStyles(node) {
    const found = {}
    for (const pseudo of ['::before', '::after']) {
      const style = getComputedStyle(node, pseudo)
      if (style.content !== 'none' && style.content !== 'normal') found[pseudo] = read(style)
    }
    if (node.hasAttribute('placeholder')) found['::placeholder'] = read(getComputedStyle(node, '::placeholder'))
    return found
  }

  function element(node) {
    const box = node.getBoundingClientRect()
    const record = {
      tag: node.localName,
      attributes: Object.fromEntries([...node.attributes].map((attribute) => [attribute.name, attribute.value])),
      style: readElement(node),
      box: [box.x, box.y, box.width, box.height],
    }
    if (node.matches('input, textarea, select')) record.value = node.value
    if (node.matches('input[type=checkbox], input[type=radio]')) record.checked = node.checked
    if (node === focused) record.focus = true
    const pseudo = pseudoStyles(node)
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
// itself; a statement such as @import is listed whole, with no
// declarations.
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

  function walk(rules, around) {
    return [...rules].flatMap((rule) => {
      const selector = head(rule)
      const own = rule.style || !rule.cssRules ? [{ around, selector, declarations: rule.style ? declarations(rule.style.cssText) : [] }] : []
      const held = rule.cssRules ? walk(rule.cssRules, [...around, selector]) : []
      return [...own, ...held]
    })
  }

  return [...document.styleSheets].flatMap((sheet) => walk(sheet.cssRules, []))
}

// The names Vite gives the built files carry a hash of their content,
// which changes with any change to the code, seen or not: each such name
// is recorded without its hash.
const HASHED = /(\/assets\/[\w.-]+?)-[\w-]{8}(\.\w+)/g

export function normalise(record) {
  const each = (node) => {
    if (node.attributes) {
      for (const [name, value] of Object.entries(node.attributes)) node.attributes[name] = value.replace(HASHED, '$1$2')
      node.children.forEach(each)
    }
  }
  each(record.document)
  return record
}
