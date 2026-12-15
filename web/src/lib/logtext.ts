// Cutting and parsing a log entry's strings for display.
//
// The server writes each mask in a command as U+E000, a token, U+E001. It
// strips both characters from the command first, so a pair can only be a
// mask. Either character anywhere else, alone or unpaired, is text, drawn
// as its code point like any other private-use character.

// The most characters of one string the App draws. The server's longest
// field is a trace, at 4,000, and it cuts commands at 2,000, so no string
// the server sends is cut here.
export const TEXT_MOST = 4000

export const OPEN = '\ue000'
export const CLOSE = '\ue001'

// The longest token read as a mask, so a pair can never hide more than a
// few characters.
const TOKEN_MOST = 64
const MARK = new RegExp(`${OPEN}([^${OPEN}${CLOSE}]{0,${TOKEN_MOST}})${CLOSE}`, 'g')

export type Run = { text: string } | { token: string }

// Cuts `text` to at most `most` code points. Returns the kept text, the
// code points shown and the total. A cut never splits a mark: a mark that
// would be split is dropped whole.
export function capText(text: string, most = TEXT_MOST): { text: string; shown: number; total: number } {
  let total = 0
  let end = -1
  for (let index = 0; index < text.length; ) {
    if (total === most) end = index
    total += 1
    index += (text.codePointAt(index) ?? 0) > 0xffff ? 2 : 1
  }
  if (end < 0) return { text, shown: total, total }
  let kept = text.slice(0, end)
  const open = kept.lastIndexOf(OPEN)
  if (open >= 0 && open > kept.lastIndexOf(CLOSE) && kept.length - open <= TOKEN_MOST + 1) kept = kept.slice(0, open)
  let shown = 0
  for (let index = 0; index < kept.length; index += (kept.codePointAt(index) ?? 0) > 0xffff ? 2 : 1) shown += 1
  return { text: kept, shown, total }
}

// Splits a command into runs of the agent's text and Theophilus marks.
export function marksIn(command: string): Run[] {
  const runs: Run[] = []
  let at = 0
  for (const found of command.matchAll(MARK)) {
    const start = found.index ?? 0
    if (start > at) runs.push({ text: command.slice(at, start) })
    runs.push({ token: found[1] })
    at = start + found[0].length
  }
  if (at < command.length) runs.push({ text: command.slice(at) })
  return runs
}
