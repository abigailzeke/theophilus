import type { Component, InjectionKey, Ref } from 'vue'
import type { BadgeVariants } from '@/components/ui/badge'
import { CheckIcon, CircleAlertIcon, ClockIcon, TriangleAlertIcon } from '@lucide/vue'

export { default as BlockList } from './BlockList.vue'
export { default as BlockMeter } from './BlockMeter.vue'
export { default as BlockMore } from './BlockMore.vue'
export { default as BlockPairs } from './BlockPairs.vue'
export { default as BlockQuestions } from './BlockQuestions.vue'
export { default as BlockRows } from './BlockRows.vue'
export { default as BlockSchedule } from './BlockSchedule.vue'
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
  // What tells it from the others of its list, where it has more than its place.
  key?: string | null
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
  // The icon that stands for it where it has no picture, in a picture's place.
  icon?: Component | null
  // Where its row leads, as a link's address, for one that opens.
  href?: string | null
  // Whether it is there to be read alone, since what it would lead to is not.
  lost?: boolean
  // A sentence of its own under its row, of what a press on it could not do.
  error?: string | null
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

// A thing of a day, in words.
export interface BlockScheduled {
  // What tells it from the others of its block.
  number: number
  // When it is, in short, as "09:30" or "14 Apr", or null where what heads it
  // says so; and when it ends, as "10:30", where there is that to say.
  when: string | null
  until?: string | null
  // Both of those as a screen reader hears them, before the title, or "".
  spoken: string
  title: string
  // How it stands, where that is anything, and the word for it.
  stands?: 'done' | 'now' | null
  says?: string
}

export interface BlockScheduleGroup {
  title?: string | null
  items: readonly BlockScheduled[]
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

// What a row that can be pressed draws over the whole of it, by its control's
// ::after, whose caller says how wide that is: a shade under a pointer and under
// a press, and the theme's ring, inside its own edge, where the keyboard's focus
// is on it.
export const ROW_SHADE = 'after:absolute after:inset-y-0.5 after:rounded-xl after:transition-colors hover:after:bg-accent focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-ring active:after:bg-pressed motion-reduce:after:transition-none'

// The lines of what a row in short says first, which has as many as its row
// has room for (the theme's `line-clamp-room`), three at the most, over a
// line under it or by itself.
export const firstLines = (isOver: boolean) => (isOver ? 'line-clamp-room-7/3' : 'line-clamp-room-2/3')
// And that line under it, which is heard and not drawn in a row too low for
// two, as one may be in very large text.
export const UNDER = '[@container(height<2.5rem)]:sr-only'
