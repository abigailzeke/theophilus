// The pages of the kit, by the names of their files in kit/pages, in order:
// what e2e/kit.mjs drives, and what e2e/part.mjs shares out.

import { readdirSync } from 'node:fs'

const FILE = /\.vue$/

export const KIT_PAGES = readdirSync(new URL('../kit/pages', import.meta.url)).filter((file) => FILE.test(file)).map((file) => file.replace(FILE, '')).sort()
