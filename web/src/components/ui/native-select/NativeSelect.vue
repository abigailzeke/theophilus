<script setup lang="ts">
import type { AcceptableValue } from 'reka-ui'

import type { HTMLAttributes } from 'vue'
import { ChevronDownIcon } from '@lucide/vue'
import { reactiveOmit, useVModel } from '@vueuse/core'
import { cn } from '@/lib/utils'

defineOptions({
  inheritAttrs: false,
})

const props = defineProps<{
  modelValue?: AcceptableValue | AcceptableValue[]
  class?: HTMLAttributes['class']
  size?: 'sm' | 'default'
}>()

const emit = defineEmits<{
  'update:modelValue': [value: AcceptableValue]
}>()

// The select shows the value it is given: a choice its owner does not
// take, by refusing it or by a save that fails, is undone when the select
// is next drawn, and not kept as a value of its own.
const modelValue = useVModel(props, 'modelValue', emit, {
  defaultValue: '',
})

const delegatedProps = reactiveOmit(props, 'class', 'size', 'modelValue')
</script>

<template>
  <div
    :class="cn('group/native-select relative w-full', props.class)"
    data-slot="native-select-wrapper"
    :data-size="props.size ?? 'default'"
  >
    <select
      v-bind="{ ...$attrs, ...delegatedProps }"
      v-model="modelValue"
      data-slot="native-select"
      class="border-input bg-card placeholder:text-muted-foreground selection:bg-primary selection:text-primary-foreground aria-invalid:border-destructive aria-invalid:ring-1 aria-invalid:ring-destructive h-field min-h-target w-full min-w-0 cursor-pointer appearance-none rounded-field border pr-10 pl-4 text-field transition-colors motion-reduce:transition-none select-none data-[size=sm]:h-target disabled:pointer-events-none disabled:cursor-not-allowed disabled:border-dashed disabled:bg-transparent disabled:text-muted-foreground"
      :data-size="props.size ?? 'default'"
    >
      <slot />
    </select>
    <ChevronDownIcon class="text-muted-foreground top-1/2 right-3.5 size-icon-sm -translate-y-1/2 pointer-events-none absolute select-none" :stroke-width="1.75" aria-hidden="true" data-slot="native-select-icon" />
  </div>
</template>
