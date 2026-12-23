import type { VariantProps } from 'class-variance-authority'
import type { ComputedRef, InjectionKey } from 'vue'
import { cva } from 'class-variance-authority'

export { default as Bubble } from './Bubble.vue'

// What a Bubble gives a Button inside it: whether its face is the button's
// ground. The button then draws itself as a ghost, whatever its caller asks.
export const BUBBLE: InjectionKey<ComputedRef<boolean>> = Symbol('bubble')

// The bubble's face is its ::before: the round button's own ground, at the
// bubble's strength, with its edge, over what passes under it, blurred. It
// takes no room, so that what the bubble holds stands where it would stand
// without one.
export const bubbleVariants = cva(
  'relative isolate before:absolute before:-z-1 before:border before:border-border before:bg-card/bubble before:shadow-control before:backdrop-blur-lg before:backdrop-saturate-140',
  {
    variants: {
      holds: {
        // Lines of words, as wide as they are: the face reaches past them on
        // every side, 6 and 4, with a card's corner, which cuts none of
        // their box off, as a tile's would.
        words: 'w-fit max-w-full before:-inset-x-1.5 before:-inset-y-1 before:rounded-card',
        // One control, a Button, round or slim, which draws no ground of its
        // own here: the face lies 4 inside its target, where the button
        // draws its hover, its held edge and its focus. The focus stands 2
        // off the face, and those 2 are the page's ground, on which it is
        // seen whatever passes.
        control: 'flex w-fit flex-none before:inset-1 before:rounded-control has-focus-visible:before:ring-2 has-focus-visible:before:ring-background',
      },
    },
  },
)
export type BubbleVariants = VariantProps<typeof bubbleVariants>
