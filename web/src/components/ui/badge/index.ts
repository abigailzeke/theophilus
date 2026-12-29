import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Badge } from './Badge.vue'
export { default as CountBadge } from './CountBadge.vue'

// A's badge is a state in a word: green for a state that is well, amber
// for one that wants something, red for one that failed, and grey for one
// that is none of these, such as one still on its way or turned off. What is so
// at this minute and not at another is in green with a line round it in dark,
// where the green alone is too near what it stands on.
export const badgeVariants = cva(
  'h-5 gap-1 rounded-full px-2 py-0.5 text-xs font-semibold [&>svg]:size-icon-sm group/badge inline-flex w-fit shrink-0 items-center justify-center overflow-hidden whitespace-nowrap [&>svg]:pointer-events-none',
  {
    variants: {
      variant: {
        default: 'bg-primary-subtle text-primary-text',
        warning: 'bg-warning-subtle text-warning',
        destructive: 'bg-destructive-subtle text-destructive',
        quiet: 'bg-muted text-muted-foreground',
        current: 'bg-primary-subtle text-primary-text dark:inset-ring dark:inset-ring-primary-edge',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  },
)
export type BadgeVariants = VariantProps<typeof badgeVariants>
