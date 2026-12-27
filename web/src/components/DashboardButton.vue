<script setup lang="ts">
// DashboardButton: the round control that opens the dashboard, with how many
// things wait for the user in every panel together, `waiting`, as a filled
// badge on its shoulder, or none where nothing waits. The number whole is
// heard in its name. It wears the outline of the control it stands beside, and
// what a press on it does is its caller's to say.
import { LayoutDashboardIcon } from '@lucide/vue'
import { computed } from 'vue'
import { CountBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { W } from '../lib/words'

const props = defineProps<{ waiting: number }>()

const name = computed(() => (props.waiting ? W.dashboard.open(props.waiting) : W.dashboard.title))
</script>

<template>
  <Button data-testid="open-dashboard" variant="outline" size="round" type="button" :title="W.dashboard.title" :aria-label="name">
    <LayoutDashboardIcon aria-hidden="true" />
    <CountBadge v-if="waiting" :count="waiting" class="absolute -top-0.5 left-9 h-4 min-w-4 -translate-x-1/2 px-1" />
  </Button>
</template>
