// The words of an element, one space between them, as the eye has them,
// without what is kept for a screen reader alone, and as a screen reader
// has them, without what is hidden from it.

function without(element: Element | null | undefined, left: string): string | null {
  if (!element) return null
  const copy = element.cloneNode(true) as Element
  for (const part of copy.querySelectorAll(left)) part.remove()
  return copy.textContent?.replace(/\s+/g, ' ').trim() ?? null
}

export const eye = (element: Element | null | undefined) => without(element, '.sr-only')
export const heard = (element: Element | null | undefined) => without(element, '[aria-hidden=true]')
