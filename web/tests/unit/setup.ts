// What every browser the App runs in gives it and jsdom does not: a
// ResizeObserver, which here observes nothing and never calls back; the boxes
// of a range's lines, of which here there are none, since jsdom lays nothing
// out; and an element's animations, of which there are none either.

class ResizeObserverStub implements ResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

globalThis.ResizeObserver = ResizeObserverStub

// A test that Node runs without jsdom has no ranges.
if (globalThis.Range) Range.prototype.getClientRects = () => [] as unknown as DOMRectList
if (globalThis.Element) Element.prototype.getAnimations = () => []
