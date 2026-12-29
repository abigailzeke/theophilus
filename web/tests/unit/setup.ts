// What every browser the App runs in gives it and jsdom does not: a
// ResizeObserver, which here observes nothing and never calls back; the boxes
// of a range's lines, of which here there are none, since jsdom lays nothing
// out; an element's animations, of which there are none either; and a press that
// comes later than what it presses was drawn.

class ResizeObserverStub implements ResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

globalThis.ResizeObserver = ResizeObserverStub

// A test that Node runs without jsdom has no ranges.
if (globalThis.Range) Range.prototype.getClientRects = () => [] as unknown as DOMRectList
if (globalThis.Element) Element.prototype.getAnimations = () => []

// A person's press comes later than the millisecond in which what it presses was
// drawn, and a test's may come in it. Vue then calls the first listener for it
// alone, and passes over every other as one that was added while it was on its
// way: the second of the two that the kit's button has, or one of what the button
// stands in. So each press, and whatever else a test sends an element, waits here
// for the next millisecond, by the machine's own clock. Under a clock that a test
// holds the wait does nothing, since Vue goes by that one, which stands still.
const { now } = Date
function nextMillisecond(): void {
  const from = now()
  while (now() === from) continue
}
if (globalThis.HTMLElement) {
  const { click } = HTMLElement.prototype
  const { dispatchEvent } = EventTarget.prototype
  HTMLElement.prototype.click = function (this: HTMLElement) {
    nextMillisecond()
    click.call(this)
  }
  EventTarget.prototype.dispatchEvent = function (this: EventTarget, event: Event) {
    nextMillisecond()
    return dispatchEvent.call(this, event)
  }
}
