// The checks that only a Mac can be asked, which the drives skip on Linux,
// where GitHub runs them, each with a line that says so and why.

// Chrome draws a glass by the GPU. Without one it draws by the processor,
// which softens nothing of what passes beneath the top's edge, tints a
// control's ground inside its ring and draws a shadow in coarser steps: what
// is read there from a glass's pixels is not what a person sees.
export const GPU = 'Chrome draws a glass by the GPU, which every machine that runs macOS has, and GitHub\'s Linux runners have none'

export const FACE = 'the widths are those of San Francisco, the typeface of macOS'

export const PACE = 'the limit is one for the processor of a machine that runs macOS, and that of a GitHub runner is slower'

// `record`, which takes a check's name first, and on Linux what skips the
// check in its place.
export const onAMac = (record, why) => (process.platform === 'linux' ? (name) => console.log(`skipped: ${name}: ${why}`) : record)
