<script setup lang="ts">
// The dashboard's page, a part of the App's own, whole: of three, twelve and
// forty tiles, with eleven panels more that are not shown; of those whose
// words are the longest there are and of those that could not be read, in
// every size; and in each of its states, each in an element named
// kit-dashboard-<state>, a view of its own beneath its top
// (kit/DashboardStand.vue). Its panels are made up, in kit/panels.ts.
// e2e/kit/dashboard-page.mjs drives it.
import DashboardStand, { type Stood } from '../DashboardStand.vue'
import { AWAY, FORTY, LONGEST, MANY_AWAY, STATES } from '../panels'

const of = (count: number) => [...FORTY.slice(0, count), ...AWAY]
const TWELVE = FORTY.slice(0, 12)
const EARLIER = new Date(2027, 3, 15, 7, 56)
const missed = { failure: 'failed', at: EARLIER }
const silent = TWELVE.map((panel) => ({ ...panel, failure: 'unreachable', unanswered: true, at: EARLIER }))

const stands: Record<string, Partial<Stood>> = {
  3: { panels: of(3) },
  12: { panels: of(12) },
  40: { panels: of(40) },
  longest: { panels: LONGEST },
  reading: { phase: 'reading' },
  failed: { phase: 'failed', failure: 'unreachable' },
  missed: { panels: TWELVE.map((panel, at) => ([1, 3, 4, 5].includes(at) ? { ...panel, ...missed } : panel)) },
  unloaded: { panels: TWELVE.slice(0, 3).map((panel, at) => (at === 1 ? { ...STATES.never, id: panel.id } : at === 2 ? { ...panel, ...missed } : panel)) },
  silent: { panels: silent },
  asking: { panels: silent.slice(0, 3), refreshing: true },
  none: { panels: MANY_AWAY },
  refused: { panels: of(3), notKept: { of: 'order', id: FORTY[0]!.id, title: FORTY[0]!.title, failure: 'unknown_panel' }, takes: false },
  fixed: { panels: of(3), arranges: false },
}
</script>

<template>
  <div class="flex flex-col gap-10 py-8">
    <h2 class="px-4 text-xl font-semibold">dashboard, page</h2>
    <DashboardStand v-for="(given, name) in stands" :key="name" :data-testid="`kit-dashboard-${name}`" :given="given" />
  </div>
</template>
