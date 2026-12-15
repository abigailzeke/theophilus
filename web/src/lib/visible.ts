// Makes every character of a text visible, wherever a tool call is shown:
// - a line feed becomes a mark and a new line;
// - a control or format character, a line or paragraph separator, and any
//   character that shows nothing becomes its code point in a mark of its
//   own. So a zero-width joiner or a direction override can never hide or
//   reorder what is shown;
// - with markNonAscii, as for a command, a path or a host, a character
//   outside ASCII is marked with its code point beside it.

export type Part =
  | { kind: 'text'; text: string }
  | { kind: 'newline' }
  | { kind: 'hidden'; code: string }
  | { kind: 'foreign'; char: string; code: string }

// Controls, format characters, the separators of lines and paragraphs, a
// lone half of a surrogate pair, private use and unassigned code points.
const HIDDEN = /^[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Cs}\p{Co}\p{Cn}]$/u

// Unicode's default-ignorable code points, as the memory's own list has
// them, as inclusive ranges, plus the blank Braille pattern (U+2800).
const IGNORABLE: ReadonlyArray<readonly [number, number]> = [
  [0x00ad, 0x00ad], [0x034f, 0x034f], [0x061c, 0x061c], [0x115f, 0x1160],
  [0x17b4, 0x17b5], [0x180b, 0x180f], [0x200b, 0x200f], [0x202a, 0x202e],
  [0x2060, 0x206f], [0x2800, 0x2800], [0x3164, 0x3164], [0xfe00, 0xfe0f],
  [0xfeff, 0xfeff], [0xffa0, 0xffa0], [0xfff0, 0xfff8], [0x1bca0, 0x1bca3],
  [0x1d173, 0x1d17a], [0xe0000, 0xe0fff],
]

export function codePoint(code: number): string {
  return `U+${code.toString(16).toUpperCase().padStart(4, '0')}`
}

export function isHidden(character: string): boolean {
  const code = character.codePointAt(0) ?? 0
  return HIDDEN.test(character) || IGNORABLE.some(([low, high]) => code >= low && code <= high)
}

export function visibleParts(text: string, options: { markNonAscii: boolean }): Part[] {
  const parts: Part[] = []
  let plain = ''
  const flush = () => {
    if (plain) parts.push({ kind: 'text', text: plain })
    plain = ''
  }
  for (const character of text) {
    const code = character.codePointAt(0) ?? 0
    if (character === '\n') {
      flush()
      parts.push({ kind: 'newline' })
    } else if (isHidden(character)) {
      flush()
      parts.push({ kind: 'hidden', code: codePoint(code) })
    } else if (options.markNonAscii && code > 0x7e) {
      flush()
      parts.push({ kind: 'foreign', char: character, code: codePoint(code) })
    } else {
      plain += character
    }
  }
  flush()
  return parts
}

// How many characters are marked: hidden ones, and non-ASCII ones when
// those are marked.
export function markCount(parts: Part[]): number {
  return parts.filter((part) => part.kind === 'hidden' || part.kind === 'foreign').length
}
