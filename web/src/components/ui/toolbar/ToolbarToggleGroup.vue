<script setup lang="ts" generic="T extends string">
import type { HTMLAttributes } from 'vue'
import { ToolbarToggleGroup } from 'reka-ui'
import { cn } from '@/lib/utils'

// A few controls of a Toolbar of which one is on, which its caller names by
// aria-label and holds: a press on another says that one, and a press on the
// one that is on says nothing.
const props = defineProps<{
  modelValue: T
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ 'update:modelValue': [value: T] }>()
</script>

<template>
  <ToolbarToggleGroup
    data-slot="toolbar-toggle-group"
    type="single"
    :model-value="modelValue"
    :class="cn('flex', props.class)"
    @update:model-value="(value) => value && emit('update:modelValue', value as T)"
  >
    <slot />
  </ToolbarToggleGroup>
</template>
