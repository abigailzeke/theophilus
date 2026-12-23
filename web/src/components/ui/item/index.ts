import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Item } from './Item.vue'
export { default as ItemActions } from './ItemActions.vue'
export { default as ItemContent } from './ItemContent.vue'
export { default as ItemDescription } from './ItemDescription.vue'
export { default as ItemFooter } from './ItemFooter.vue'
export { default as ItemGroup } from './ItemGroup.vue'
export { default as ItemHeader } from './ItemHeader.vue'
export { default as ItemLink } from './ItemLink.vue'
export { default as ItemText } from './ItemText.vue'
export { default as ItemTitle } from './ItemTitle.vue'

// A's item is a row of a list split by hairlines: what it is, then its
// actions at its end, level with its top; or, as a row of plain words,
// level with their middle.
export const itemVariants = cva(
  'gap-x-3 gap-y-2 py-3 group/item flex w-full flex-wrap',
  {
    variants: {
      align: {
        start: 'items-start',
        center: 'items-center',
      },
    },
    defaultVariants: {
      align: 'start',
    },
  },
)

export type ItemVariants = VariantProps<typeof itemVariants>
