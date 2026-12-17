import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Button } from './Button.vue'

export const buttonVariants = cva(
  'aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 aria-invalid:border-destructive dark:aria-invalid:border-destructive/50 rounded-control border border-input bg-clip-padding text-control font-medium aria-invalid:ring-3 active:not-aria-[haspopup]:not-aria-disabled:translate-y-px [&_svg:not([class*=size-])]:size-4 group/button inline-flex shrink-0 items-center justify-center whitespace-nowrap transition-all motion-reduce:transition-none select-none disabled:pointer-events-none disabled:bg-transparent disabled:text-muted-foreground aria-disabled:bg-transparent aria-disabled:text-muted-foreground [&_svg]:pointer-events-none [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'border-primary-edge bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed',
        outline: 'bg-card hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground',
        ghost: 'border-transparent hover:bg-accent hover:text-accent-foreground aria-expanded:bg-accent aria-expanded:text-accent-foreground',
      },
      size: {
        // A pill of 44 points at the least, its edge dashed when held.
        'default': 'min-h-target min-w-target gap-2 px-5 disabled:border-dashed disabled:border-input aria-disabled:border-dashed aria-disabled:border-input',
        // The same pill at a field's height, as a sheet's answers and the
        // first start's Continue are drawn.
        'tall': 'h-field min-h-target min-w-target gap-2 px-5 disabled:border-dashed disabled:border-input aria-disabled:border-dashed aria-disabled:border-input',
        // A face of 36 inside the target of 44 that every control keeps: the
        // button's box is the target, and its ::before draws the face.
        'round': 'relative size-target border-0 p-0 before:absolute before:inset-1 before:rounded-full before:border before:transition-colors motion-reduce:before:transition-none focus-visible:outline-none focus-visible:before:outline-3 focus-visible:before:outline-offset-2 focus-visible:before:outline-ring [&_svg]:relative [&_svg:not([class*=size-])]:size-5',
      },
    },
    compoundVariants: [
      {
        variant: 'default',
        size: 'round',
        class: 'bg-transparent hover:bg-transparent active:bg-transparent before:border-primary-edge before:bg-primary hover:before:bg-primary-hover active:before:bg-primary-pressed disabled:before:border-transparent disabled:before:bg-muted aria-disabled:before:border-transparent aria-disabled:before:bg-muted',
      },
      {
        variant: 'outline',
        size: 'round',
        class: 'bg-transparent hover:bg-transparent aria-expanded:bg-transparent before:border-border before:bg-card before:shadow-control hover:before:bg-muted disabled:before:border-dashed disabled:before:border-input disabled:before:bg-transparent disabled:before:shadow-none aria-disabled:before:border-dashed aria-disabled:before:border-input aria-disabled:before:bg-transparent aria-disabled:before:shadow-none',
      },
    ],
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)
export type ButtonVariants = VariantProps<typeof buttonVariants>
