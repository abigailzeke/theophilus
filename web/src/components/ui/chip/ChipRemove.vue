<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { XIcon } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

// The chip's own control, that takes it away: a round ghost Button of the
// target's size, its cross in grey. Its caller names it by what it takes
// away, since a cross alone says nothing to a screen reader.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <Button variant="ghost" type="button" :class="cn('shrink-0 p-0 text-muted-foreground', props.class)">
    <XIcon class="size-icon-sm" :stroke-width="1.75" aria-hidden="true" />
  </Button>
</template>
