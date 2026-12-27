// The paths of the server's routes, each built from a template, a value in
// it percent-encoded; and the one address of a file under outputs/, which
// whoever draws it, opens it or shares it takes from here, so that the browser
// loads it once. The version it names is the one that the server last told of, so
// that a file that has changed since is at another address, and is drawn anew,
// once what tells of it, its list or the dashboard, is read again; what was
// loaded of the older one may be drawn or shared until then.

// Half of a surrogate pair, which encodeURIComponent cannot encode (it
// throws).
export const HALF_PAIR = /\p{Surrogate}/u

// Builds a path from a template, percent-encoding each value. Returns null
// when a value holds a lone surrogate.
export function pathOf(parts: TemplateStringsArray, ...values: string[]): string | null {
  if (values.some((value) => HALF_PAIR.test(value))) return null
  return parts.reduce((path, part, index) => path + encodeURIComponent(values[index - 1]) + part)
}

// The address of the bytes of a file under outputs/, by its path there. It
// names the file's version, which the server passes over: its size with the
// nanosecond since 1970 that it was last changed, by which the server tells one
// version from another too. Where either is not told, as null, it names none,
// since neither is one by itself. Null for a path that no address can carry.
export function outputAddress(path: string, bytes: number | null, changed: bigint | null): string | null {
  const address = pathOf`/api/outputs/${path}`
  return address === null || bytes === null || changed === null ? address : `${address}?version=${bytes}-${changed}`
}
