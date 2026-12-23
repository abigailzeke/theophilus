// What a panel of the dashboard is about, as one word the server gives with
// it: its mark. It is a word of its own and not the panel's ID, so that a
// panel made tomorrow says what it is about by one of these, and is drawn
// as the others of its kind are. Which icon stands for one is
// PanelMark.vue's to say.

export const MARKS = ['queue', 'memory', 'usage', 'context', 'files', 'calendar', 'mail', 'tool'] as const
export type Mark = (typeof MARKS)[number]

// A mark from untrusted JSON: a panel with none, or with one this App does
// not know, is about a tool.
export const markOf = (given: unknown): Mark => MARKS.find((mark) => mark === given) ?? 'tool'
