// What every browser the App runs in gives it and jsdom does not: a
// ResizeObserver, which here observes nothing and never calls back.

class ResizeObserverStub implements ResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}

globalThis.ResizeObserver = ResizeObserverStub
