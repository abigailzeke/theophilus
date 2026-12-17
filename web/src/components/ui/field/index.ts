import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

// A field: its label above its control, or beside it in one row, as the
// log's filters set a label beside its select.
export const fieldVariants = cva('group/field flex w-full', {
  variants: {
    orientation: {
      vertical: 'flex-col gap-1.5 *:w-full [&>.sr-only]:w-auto',
      horizontal: 'flex-row items-center gap-2 *:data-[slot=field-label]:shrink-0',
    },
  },
  defaultVariants: {
    orientation: 'vertical',
  },
})

export type FieldVariants = VariantProps<typeof fieldVariants>

export { default as Field } from './Field.vue'
export { default as FieldDescription } from './FieldDescription.vue'
export { default as FieldError } from './FieldError.vue'
export { default as FieldGroup } from './FieldGroup.vue'
export { default as FieldLabel } from './FieldLabel.vue'
export { default as FieldLegend } from './FieldLegend.vue'
export { default as FieldSeparator } from './FieldSeparator.vue'
export { default as FieldSet } from './FieldSet.vue'
