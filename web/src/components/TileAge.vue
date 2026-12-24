<script setup lang="ts">
// TileAge: how old what a tile shows is, in short, and before it the
// failure's mark, where the last read of the panel failed, or, while it is
// asked for again, the spinner in that mark's place; or either of the two
// alone, where there is no age. Which of them there is to say is its tile's
// to know. It is never cut: what stands beside it is. It is for the eye
// alone, since the title's name and the tile's status say both in words.
import { TriangleAlertIcon } from '@lucide/vue'
import { Spinner } from '@/components/ui/spinner'

defineProps<{ age: string | null; failed: boolean; refreshing: boolean }>()
</script>

<template>
  <span :data-testid="age === null ? undefined : 'tile-age'" class="flex shrink-0 items-center gap-0.75 text-xs font-normal whitespace-nowrap text-muted-foreground tabular-nums" aria-hidden="true">
    <Spinner v-if="refreshing" /><TriangleAlertIcon v-else-if="failed" data-testid="tile-failed" class="size-3.5 text-destructive" />{{ age }}
  </span>
</template>
