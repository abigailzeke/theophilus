import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Button } from './Button.vue'

// A round button: its box the target of 44 that every control keeps, and
// its ::before the face, inset from it, which draws its fill, its edge and
// its ring.
const ROUND = 'relative size-target border-0 p-0 before:absolute before:rounded-full before:border before:transition-colors motion-reduce:before:transition-none focus-visible:outline-none focus-visible:before:outline-3 focus-visible:before:outline-offset-2 focus-visible:before:outline-ring [&_svg]:relative'
// The outline face of a round button, at rest and held.
const ROUND_OUTLINE = 'bg-transparent hover:bg-transparent before:border-border before:bg-card before:shadow-control hover:before:bg-muted disabled:before:border-dashed disabled:before:border-input disabled:before:bg-transparent disabled:before:shadow-none aria-disabled:before:border-dashed aria-disabled:before:border-input aria-disabled:before:bg-transparent aria-disabled:before:shadow-none'

// The ghost face of a round button, as one in a Bubble is drawn, on the
// bubble's own face: nothing at rest, and its hover and its held edge.
const ROUND_GHOST = 'bg-transparent hover:bg-transparent before:border-transparent hover:before:bg-accent disabled:before:border-dashed disabled:before:border-input disabled:before:bg-transparent aria-disabled:before:border-dashed aria-disabled:before:border-input aria-disabled:before:bg-transparent'

// The face of a round button on a Glass: what the glass variant draws on a
// button's whole box, drawn on the face.
const ROUND_GLASS = 'bg-transparent hover:bg-transparent active:bg-transparent focus-visible:bg-transparent before:border-transparent hover:before:bg-glass-hover active:before:bg-glass-hover focus-visible:before:bg-background focus-visible:before:outline-offset-0'

export const buttonVariants = cva(
  'aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 aria-invalid:border-destructive dark:aria-invalid:border-destructive/50 rounded-control border border-input bg-clip-padding text-control font-medium aria-invalid:ring-3 active:not-aria-[haspopup]:not-aria-disabled:translate-y-px [&_svg:not([class*=size-])]:size-4 group/button inline-flex shrink-0 items-center justify-center whitespace-nowrap transition-all motion-reduce:transition-none select-none disabled:pointer-events-none disabled:bg-transparent disabled:text-muted-foreground aria-disabled:bg-transparent aria-disabled:text-muted-foreground [&_svg]:pointer-events-none [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'border-primary-edge bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed',
        outline: 'bg-card hover:bg-muted hover:text-foreground',
        ghost: 'border-transparent hover:bg-accent hover:text-accent-foreground',
        // A control on a Glass, which is its ground: nothing of its own at
        // rest. Its hover adds light to the glass, and its focus fills it
        // with the page's ground, on which the ring round it is seen
        // whatever passes. Held, its mark is the ink let through, which
        // holds 3 to 1 there where the muted ink would not.
        glass: 'border-0 hover:bg-glass-hover active:bg-glass-hover focus-visible:bg-background focus-visible:outline-offset-0 disabled:text-foreground/70 aria-disabled:text-foreground/70',
      },
      size: {
        // A pill of 44 points at the least, its edge dashed when held.
        'default': 'min-h-target min-w-target gap-2 px-5 disabled:border-dashed disabled:border-input aria-disabled:border-dashed aria-disabled:border-input',
        // The same pill at a field's height, as a sheet's answers and the
        // first start's Continue are drawn.
        'tall': 'h-field min-h-target min-w-target gap-2 px-5 disabled:border-dashed disabled:border-input aria-disabled:border-dashed aria-disabled:border-input',
        // A pill whose face is the round button's 36 inside the same target,
        // for a ghost's words beside round buttons: its clear edge of 4 is
        // the room round the face, and its focus stands as far from the face
        // as theirs.
        'slim': 'min-h-target min-w-target gap-2 border-4 px-4 -outline-offset-2',
        // A face of 36 inside the target of 44 that every control keeps: the
        // button's box is the target, and its ::before draws the face.
        'round': `${ROUND} before:inset-1 [&_svg:not([class*=size-])]:size-5`,
        // A face of 24 inside the same target, for a control that stands
        // on what it acts on, as a tray's item's remove control does.
        'round-small': `${ROUND} before:inset-2.5 [&_svg:not([class*=size-])]:size-3.5`,
        // The same target round a figure that is its own face, as a
        // portrait of 40 is: its ring stands off the figure as far as a
        // round button's does off its face, and the gap between them is
        // filled with the page's ground, so that the ring is seen over
        // whatever passes under it.
        'figure': 'size-target border-0 p-0 focus-visible:bg-background focus-visible:outline-offset-0',
      },
    },
    compoundVariants: [
      {
        variant: 'glass',
        size: 'round',
        class: ROUND_GLASS,
      },
      {
        variant: 'default',
        size: 'round',
        class: 'bg-transparent hover:bg-transparent active:bg-transparent before:border-primary-edge before:bg-primary hover:before:bg-primary-hover active:before:bg-primary-pressed disabled:before:border-transparent disabled:before:bg-muted aria-disabled:before:border-transparent aria-disabled:before:bg-muted',
      },
      {
        variant: 'outline',
        size: ['round', 'round-small'],
        class: ROUND_OUTLINE,
      },
      {
        variant: 'ghost',
        size: ['round', 'round-small'],
        class: ROUND_GHOST,
      },
    ],
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)
export type ButtonVariants = VariantProps<typeof buttonVariants>
