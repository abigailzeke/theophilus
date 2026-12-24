import type { Component } from 'vue'
import type { BadgeVariants } from '@/components/ui/badge'
import { CheckIcon, CircleAlertIcon, CircleQuestionMarkIcon, ClockIcon, EyeIcon, MessageSquareTextIcon, TriangleAlertIcon } from '@lucide/vue'

export { default as BlockList } from './BlockList.vue'
export { default as BlockMeter } from './BlockMeter.vue'
export { default as BlockPairs } from './BlockPairs.vue'
export { default as BlockQuestions } from './BlockQuestions.vue'
export { default as BlockStatus } from './BlockStatus.vue'
export { default as BlockText } from './BlockText.vue'

// The blocks of a panel: each draws one kind of thing as a group of a card,
// split from the next by the card's hairline, and knows only what it is
// given, in words ready to be read. Every string is drawn as plain text,
// and one that is given apart from the words round it is isolated, so that
// a mark of direction in it turns none of them.

export interface BlockItem {
  title: string
  // A line of its own, in the text's colour.
  note?: string | null
  // The last line, in grey.
  facts?: string | null
  // The address of its picture.
  picture?: string | null
}

// What a question asks for, each by its mark: an answer, to review a file, or
// to comment on one.
export const BLOCK_ASKS: Record<'answer' | 'review' | 'comment', Component> = {
  answer: CircleQuestionMarkIcon,
  review: EyeIcon,
  comment: MessageSquareTextIcon,
}

export interface BlockQuestion {
  // What tells it from the others of its block.
  number: number
  asks: keyof typeof BLOCK_ASKS
  // What it asks for, in words, for whoever cannot see the mark.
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
}

export interface BlockPair {
  name: string
  value: string
}

// How something stands, as a badge: well in green; on its way or not known
// yet in grey; wanting something in amber; and wrong in red.
export const BLOCK_TONES: Record<'good' | 'waiting' | 'wanting' | 'wrong', { variant: NonNullable<BadgeVariants['variant']>, icon: Component }> = {
  good: { variant: 'default', icon: CheckIcon },
  waiting: { variant: 'quiet', icon: ClockIcon },
  wanting: { variant: 'warning', icon: TriangleAlertIcon },
  wrong: { variant: 'destructive', icon: CircleAlertIcon },
}
export type BlockTone = keyof typeof BLOCK_TONES
