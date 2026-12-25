<script setup lang="ts">
// PanelShapes: what stands in an opened panel while it is read for the first
// time, in the place and at the height of what its definition says it will
// hold (lib/dashboard.ts, `awaits`), so that little moves as it comes: rows
// of words; rows that each have a picture; or a reading, its name, its bar
// and a line under them. The hairlines are the ones that will stand there.
// They are for the eye alone: that the panel is loading is heard elsewhere.
import { Skeleton } from '@/components/ui/skeleton'
import type { Awaited } from '../lib/dashboard'

withDefaults(defineProps<{ awaits: Awaited; rows?: number }>(), { rows: 3 })

// Words are of no one length.
const TITLES = ['w-36', 'w-48', 'w-28', 'w-40']
const LINES = ['w-52', 'w-32', 'w-44', 'w-24']
</script>

<template>
  <div data-testid="panel-shapes" :data-awaits="awaits" class="divide-y divide-border-subtle px-4 dark:[--color-meter-track:--alpha(var(--color-input)/40%)]" aria-hidden="true">
    <template v-if="awaits === 'reading'">
      <div class="flex flex-col gap-2 pt-3 pb-4">
        <div class="flex h-5 items-center justify-between"><Skeleton class="h-3.5 w-20" /><Skeleton class="h-3 w-9" /></div>
        <Skeleton class="h-1.5 w-full" />
      </div>
      <div class="box-content flex h-11 items-center justify-between"><Skeleton class="h-3 w-16" /><Skeleton class="h-3 w-40" /></div>
    </template>
    <template v-else>
      <div v-for="row in rows" :key="row" class="box-content flex h-16.5 items-center gap-3">
        <Skeleton v-if="awaits === 'pictures'" class="size-10 shrink-0 rounded-sm" />
        <div class="flex min-w-0 flex-1 flex-col gap-2.5"><Skeleton :class="['h-3.5', TITLES[(row - 1) % TITLES.length]]" /><Skeleton :class="['h-3', LINES[(row - 1) % LINES.length]]" /></div>
      </div>
    </template>
  </div>
</template>
