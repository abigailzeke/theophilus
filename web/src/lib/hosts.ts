// A host as the browser's URL parser reads it in an address. Returns null
// when it cannot be parsed as a host.

export function browserHost(host: string): string | null {
  try {
    return new URL(`http://${host}/`).hostname || null
  } catch {
    return null
  }
}
