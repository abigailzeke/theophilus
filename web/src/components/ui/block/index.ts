import type { Component, InjectionKey, Ref } from 'vue'
import type { BadgeVariants } from '@/components/ui/badge'
import { CheckIcon, CircleAlertIcon, ClockIcon, TriangleAlertIcon } from '@lucide/vue'

export { default as BlockList } from './BlockList.vue'
export { default as BlockMeter } from './BlockMeter.vue'
export { default as BlockPairs } from './BlockPairs.vue'
export { default as BlockQuestions } from './BlockQuestions.vue'
export { default as BlockRows } from './BlockRows.vue'
export { default as BlockStatus } from './BlockStatus.vue'
export { default as BlockText } from './BlockText.vue'

// The blocks of a panel: each draws one kind of thing as a group of a card,
// split from the next by the card's hairline, and knows only what it is
// given, in words ready to be read. Every string is drawn as plain text,
// and one that is given apart from the words round it is isolated, so that
// a mark of direction in it turns none of them.

// What a place whose edges cover some of what passes them, as an opened
// panel's do, tells the blocks in it, by OPEN_PART: the heights in the window
// between which it hides less than half of anything. It tells them anew each
// time that what it holds has moved, or is other than it was, so that a block
// that is told reads where its own words stand by then. Before it has been
// measured it tells nothing, and a place that covers nothing never does: a
// block there stands as if all of it were in the open.
export interface OpenPart {
  top: number
  bottom: number
}
export const OPEN_PART: InjectionKey<Readonly<Ref<OpenPart | null>>> = Symbol('open part')

export interface BlockItem {
  title: string
  // A line of its own, in the text's colour.
  note?: string | null
  // The last line, in grey.
  facts?: string | null
  // The address of its picture.
  picture?: string | null
  // How it stands, as a mark, where it has a state of its own. The state's
  // words are among its facts.
  tone?: BlockTone | null
}

export interface BlockQuestion {
  // What tells it from the others of its block.
  number: number
  // What it asks for, in words, as a screen reader hears it.
  says: string
  question: string
  // The answer suggested: whose it is, as "Lark suggests:"; the suggestion,
  // and the stop after it, or "" where it ends by itself; and why.
  suggestion?: { by: string, words: string, stop: string, why?: string | null } | null
  // A reason given where nothing is suggested: whose it is, as "Lark says:",
  // and the reason.
  reason?: { by: string, words: string } | null
  // The name of the file it is about.
  file?: string | null
  // The address of that file's picture.
  picture?: string | null
  // The words it is heard by as a control, as "Reply: Which night?", where
  // it can be pressed.
  reply?: string | null
  // How it stands: asked, where nothing is said; quoted in the message that
  // is being written; or answered; and the line that says so, which takes
  // the place of what is suggested.
  state?: 'asked' | 'quoted' | 'answered'
  stands?: string | null
}

export interface BlockPair {
  name: string
  value: string
}

// How something stands, by its icon, in a badge or, by itself, in its ink:
// well in green; on its way or not known yet in grey; wanting something in
// amber; and wrong in red.
export const BLOCK_TONES: Record<'good' | 'waiting' | 'wanting' | 'wrong', { variant: NonNullable<BadgeVariants['variant']>, ink: string, icon: Component }> = {
  good: { variant: 'default', ink: 'text-primary-text', icon: CheckIcon },
  waiting: { variant: 'quiet', ink: 'text-muted-foreground', icon: ClockIcon },
  wanting: { variant: 'warning', ink: 'text-warning', icon: TriangleAlertIcon },
  wrong: { variant: 'destructive', ink: 'text-destructive', icon: CircleAlertIcon },
}
export type BlockTone = keyof typeof BLOCK_TONES

// The lines of what a row in short says first, which has as many as its row
// has room for (the theme's `line-clamp-room`), three at the most, over a
// line under it or by itself.
export const firstLines = (isOver: boolean) => (isOver ? 'line-clamp-room-7/3' : 'line-clamp-room-2/3')
// And that line under it, which is heard and not drawn in a row too low for
// two, as one may be in very large text.
export const UNDER = '[@container(height<2.5rem)]:sr-only'
