<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { Label } from '@/components/ui/label'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <Label
    data-slot="field-label"
    :class="cn(
      'gap-2 group-data-[disabled=true]/field:text-muted-foreground group/field-label peer/field-label flex w-fit',
      props.class,
    )"
  >
    <slot />
  </Label>
</template>
