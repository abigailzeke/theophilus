import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Button } from './Button.vue'

export const buttonVariants = cva(
  'focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 aria-invalid:border-destructive dark:aria-invalid:border-destructive/50 rounded-full border border-transparent bg-clip-padding text-sm font-medium aria-invalid:ring-3 active:not-aria-[haspopup]:translate-y-px [&_svg:not([class*=size-])]:size-4 group/button inline-flex shrink-0 items-center justify-center whitespace-nowrap transition-all motion-reduce:transition-none outline-none select-none disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed',
        outline: 'border-border bg-input/30 hover:bg-input/50 hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground',
        ghost: 'hover:bg-accent hover:text-accent-foreground aria-expanded:bg-accent aria-expanded:text-accent-foreground',
      },
      size: {
        'default': 'h-9 gap-1.5 px-3 has-data-[icon=inline-end]:pr-2.5 has-data-[icon=inline-start]:pl-2.5',
        // A face of 36 inside the target of 44 that every control keeps: the
        // button's box is the target, and its ::before draws the face.
        'round': 'relative size-target p-0 before:absolute before:inset-1 before:rounded-full before:border before:transition-colors motion-reduce:before:transition-none focus-visible:outline-none focus-visible:before:outline-3 focus-visible:before:outline-offset-2 focus-visible:before:outline-ring [&_svg]:relative [&_svg:not([class*=size-])]:size-5',
      },
    },
    compoundVariants: [
      {
        variant: 'default',
        size: 'round',
        class: 'bg-transparent hover:bg-transparent active:bg-transparent before:border-primary-edge before:bg-primary hover:before:bg-primary-hover active:before:bg-primary-pressed disabled:opacity-100 disabled:text-muted-foreground disabled:before:border-transparent disabled:before:bg-muted',
      },
    ],
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)
export type ButtonVariants = VariantProps<typeof buttonVariants>
