<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { useVModel } from '@vueuse/core'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
  defaultValue?: string | number
  modelValue?: string | number
}>()

const emits = defineEmits<{
  (e: 'update:modelValue', payload: string | number): void
}>()

const modelValue = useVModel(props, 'modelValue', emits, {
  passive: true,
  defaultValue: props.defaultValue,
})
</script>

<template>
  <!-- A's field of several lines, with the input's face: it rests at the
       board's 5.5rem and grows with its words, and it stops at eight lines
       with its padding and its edge, past which it scrolls, the caret kept
       in view. It has no grip, which would leave it at one height. -->
  <textarea
    v-model="modelValue"
    data-slot="textarea"
    :class="cn('bg-card border-input aria-invalid:border-destructive aria-invalid:ring-1 aria-invalid:ring-destructive block min-h-22 max-h-54.5 field-sizing-content w-full min-w-0 resize-none rounded-field border px-4 py-3 text-field transition-colors motion-reduce:transition-none placeholder:text-muted-foreground disabled:pointer-events-none disabled:cursor-not-allowed disabled:border-dashed disabled:bg-transparent disabled:text-muted-foreground', props.class)"
  />
</template>
