// A stand-in for where a browser draws words, since jsdom draws none: each run
// of words has the one line that `lines` gives for it, by its top in the window
// and its height, and every other none. It stands until end() is called.

export function lineBoxes(lines: (words: string) => [top: number, height: number] | undefined) {
  const { getClientRects } = Range.prototype
  Range.prototype.getClientRects = function (this: Range) {
    const line = lines(this.toString().trim())
    return (line ? [new DOMRect(0, line[0], 100, line[1])] : []) as unknown as DOMRectList
  }
  return { end: () => void Object.assign(Range.prototype, { getClientRects }) }
}
