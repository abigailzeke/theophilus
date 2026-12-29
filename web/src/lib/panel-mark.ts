// What a panel of the dashboard is about, as one word the server gives with
// it: its mark. It is a word of its own and not the panel's ID, so that a
// panel made tomorrow says what it is about by one of these, and is drawn
// as the others of its kind are. A panel about nothing but a tool has the
// mark `tool`, and is told from the next by its kind, the word for where
// its tool comes from. Which icon stands for each is PanelMark.vue's to say.

export const MARKS = ['queue', 'memory', 'usage', 'context', 'files', 'calendar', 'mail', 'subagents', 'tool'] as const
export type Mark = (typeof MARKS)[number]

// A mark from untrusted JSON: a panel with none, or with one this App does
// not know, is about a tool.
export const markOf = (given: unknown): Mark => MARKS.find((mark) => mark === given) ?? 'tool'

// The kinds of the server's tool registry, in the order they are listed in:
// the services installed with Theophilus, the user's account, the user's own
// list, what the agent is built with, and Theophilus.
export const KINDS = ['module', 'account', 'connection', 'built-in', 'own'] as const
export type Kind = (typeof KINDS)[number]

// A kind from untrusted JSON, or null where there is none, or none this App
// knows: that tool is drawn as a tool, and never as one of another kind.
export const kindOf = (given: unknown): Kind | null => KINDS.find((kind) => kind === given) ?? null
