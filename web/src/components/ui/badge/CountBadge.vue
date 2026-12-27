<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { computed } from 'vue'
import { cn } from '@/lib/utils'
import Badge from './Badge.vue'

// How many things wait, as a filled disc that widens with its figures: the
// number whole to MOST, and "99+" past it, since no more than that is read at
// a glance. It is for the eye alone: whoever it stands on says the number
// whole in its own name.
const props = defineProps<{
  count: number
  class?: HTMLAttributes['class']
}>()

const MOST = 99
const says = computed(() => (props.count > MOST ? `${MOST}+` : String(props.count)))
</script>

<template>
  <Badge
    data-slot="count-badge"
    aria-hidden="true"
    :class="cn('min-w-5 bg-primary px-1.5 text-primary-foreground tabular-nums dark:bg-primary-text dark:text-background', props.class)"
  >
    {{ says }}
  </Badge>
</template>
