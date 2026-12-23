// The device a test means, by the media queries it matches, since jsdom has
// no matchMedia: each answer is told of a change, as a browser's is. Returns
// what makes the device match otherwise, and tells every answer given.
export function media(matching: (query: string) => boolean): (matching: (query: string) => boolean) => void {
  let matches = matching
  const given: Array<EventTarget & { media: string; matches: boolean }> = []
  window.matchMedia = ((query: string) => {
    const list = Object.assign(new EventTarget(), { media: query, matches: matches(query) })
    given.push(list)
    return list
  }) as unknown as typeof window.matchMedia
  return (now) => {
    matches = now
    for (const list of given) {
      list.matches = matches(list.media)
      list.dispatchEvent(Object.assign(new Event('change'), { media: list.media, matches: list.matches }))
    }
  }
}

// A device with a keyboard and a pointer.
export const desktop = (query: string) => query.includes('hover') || query.includes('fine')
