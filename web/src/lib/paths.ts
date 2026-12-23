// The paths of the server's routes, each built from a template, a value in
// it percent-encoded.

// Half of a surrogate pair, which encodeURIComponent cannot encode (it
// throws).
export const HALF_PAIR = /\p{Surrogate}/u

// Builds a path from a template, percent-encoding each value. Returns null
// when a value holds a lone surrogate.
export function pathOf(parts: TemplateStringsArray, ...values: string[]): string | null {
  if (values.some((value) => HALF_PAIR.test(value))) return null
  return parts.reduce((path, part, index) => path + encodeURIComponent(values[index - 1]) + part)
}
