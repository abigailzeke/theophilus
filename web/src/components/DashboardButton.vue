<script setup lang="ts">
// DashboardButton: the round control that opens the dashboard, with how many
// things wait for the user in every panel together, `waiting`, as a filled
// badge on its shoulder, or none where nothing waits. The number whole is
// heard in its name. It is bare, as the control it stands beside, with the
// box's glass for its ground, and what a press on it does is its caller's to
// say. Its mark and its badge are measured by its own target and not by the
// text, so that in text of any size both stay on it, and the badge, which begins
// an eleventh of the target over it, ends where the mark begins and covers none
// of it, whatever its figures.
import { LayoutDashboardIcon } from '@lucide/vue'
import { computed } from 'vue'
import { CountBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { W } from '../lib/words'

const props = defineProps<{ waiting: number }>()

const BADGE =
  'absolute -top-[calc(var(--spacing-target)/11)] left-[calc(var(--spacing-target)*9/11)] h-[calc(var(--spacing-target)*4/11)] min-w-[calc(var(--spacing-target)*4/11)] -translate-x-1/2 px-[calc(var(--spacing-target)/11)] text-[calc(var(--spacing-target)*3/11)]/none'

const name = computed(() => (props.waiting ? W.dashboard.open(props.waiting) : W.dashboard.title))
</script>

<template>
  <Button data-testid="open-dashboard" variant="glass" size="round" type="button" :title="W.dashboard.title" :aria-label="name">
    <LayoutDashboardIcon class="size-mark" aria-hidden="true" />
    <CountBadge v-if="waiting" :count="waiting" :class="BADGE" />
  </Button>
</template>
