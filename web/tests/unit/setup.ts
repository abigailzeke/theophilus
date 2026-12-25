// What every browser the App runs in gives it and jsdom does not: a
// ResizeObserver, which here observes nothing and never calls back; and the
// boxes of a range's lines, of which here there are none, since jsdom lays
// nothing out.

class ResizeObserverStub implements ResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

globalThis.ResizeObserver = ResizeObserverStub

// A test that Node runs without jsdom has no ranges.
if (globalThis.Range) Range.prototype.getClientRects = () => [] as unknown as DOMRectList
