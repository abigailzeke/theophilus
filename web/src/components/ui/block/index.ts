import type { Component } from 'vue'
import type { BadgeVariants } from '@/components/ui/badge'
import { CheckIcon, CircleAlertIcon, ClockIcon, TriangleAlertIcon } from '@lucide/vue'

export { default as BlockList } from './BlockList.vue'
export { default as BlockMeter } from './BlockMeter.vue'
export { default as BlockPairs } from './BlockPairs.vue'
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
