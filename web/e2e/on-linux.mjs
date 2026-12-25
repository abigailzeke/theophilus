// What a drive does on Linux, where GitHub runs it, with a check that cannot
// be asked there, or that is known to fail there: each prints a line that
// says so and why. Anywhere else the check is recorded as any other is.

const LINUX = process.platform === 'linux'

// Why a check is skipped there.
//
// Chrome draws a glass by the GPU. Without one it draws by the processor,
// which softens nothing of what passes beneath the top's edge, tints a
// control's ground inside its ring and draws a shadow in coarser steps: what
// is read there from a glass's pixels is not what a person sees.
export const GPU = 'Chrome draws a glass by the GPU, which every machine that runs macOS has, and GitHub\'s Linux runners have none'
export const FACE = 'the widths are those of San Francisco, the typeface of macOS'
export const PACE = 'the limit is one for the processor of a machine that runs macOS, and that of a GitHub runner is slower'

// `record`, which takes a check's name, whether it holds and its detail; on
// Linux, what skips the check in its place.
export const skippedOnLinux = (record, why) => (LINUX ? (name) => console.log(`skipped: ${name}: ${why}`) : record)

// `record`; on Linux, what expects the check to fail, by a detail that
// `known` matches: a failure by any other is recorded, and so is a pass.
export const failsOnLinux = (record, why, known) => (LINUX ? (name, ok, detail) => (!ok && known.test(detail) ? console.log(`xfailed: ${name}: ${why} (${detail})`) : record(name, ok, detail)) : record)
