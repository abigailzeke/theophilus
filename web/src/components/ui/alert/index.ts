import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Alert } from './Alert.vue'
export { default as AlertAction } from './AlertAction.vue'
export { default as AlertDescription } from './AlertDescription.vue'
export { default as AlertTitle } from './AlertTitle.vue'

// A's band: an icon that carries the tone, the App's words in the text's
// own colour beside it, and an action at its end, each in a column of its
// own. With an action, the icon and the words sit level with its middle.
export const alertVariants = cva('grid grid-cols-[auto_minmax(0,1fr)_auto] items-start gap-x-3 min-h-target rounded-md border p-2 pl-3.5 text-left text-sm text-foreground *:[svg]:row-span-2 *:[svg]:mt-1.5 has-data-[slot=alert-action]:*:[svg]:mt-3.5 *:[svg]:text-muted-foreground *:[svg:not([class*=size-])]:size-icon-sm group/alert relative w-full', {
  variants: {
    variant: {
      default: 'bg-card',
      destructive: 'bg-destructive-subtle border-transparent *:[svg]:text-destructive',
      warning: 'bg-warning-subtle border-transparent *:[svg]:text-warning',
      quiet: 'bg-sunken border-border-subtle',
    },
  },
  defaultVariants: {
    variant: 'default',
  },
})

export type AlertVariants = VariantProps<typeof alertVariants>
