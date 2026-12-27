<script setup lang="ts">
// ReplyEnded: the App's line about a reply that was ended before it was whole
// (`ended`, in the server's word), or that is being stopped at the user's
// (`stopping`). It stands under what its sentence names, at that one's side:
// under the reply where something of it was kept, and otherwise under the
// user's own message (`side`). It is in no tile, small, and begins with a mark,
// so that it is read as neither's words.
//
// Its sentence is endedLine()'s (lib/words.ts), and there is no line for a word
// that the App does not know. Its mark, its weight and its ink are this part's,
// by the same word. The four differ by their mark as well as by their ink: a
// reply stopped is no failure, but the square that was pressed, in grey, no
// heavier than a time, which stands from the press on, so that only the words
// change as the reply ends; one that reached the time limit, or was cut off as
// the server was stopped, is a caution, in amber; and one that the agent left is
// a failure, with the mark and the red of every other.
//
// It has no role, since the conversation's one status says it to a user who
// cannot see it.
import { CircleAlertIcon, CircleStopIcon, ServerOffIcon, TimerOffIcon } from '@lucide/vue'
import { computed, type Component } from 'vue'
import type { Side } from '../lib/tiles'
import { endedLine, W } from '../lib/words'

const props = defineProps<{ ended?: string; stopping?: boolean; side: Side }>()

const STOPPED = { mark: CircleStopIcon, ink: 'text-muted-foreground' }
const LOOKS: Record<string, { mark: Component; ink: string }> = {
  stopped: STOPPED,
  timed_out: { mark: TimerOffIcon, ink: 'font-medium text-warning' },
  server_stopped: { mark: ServerOffIcon, ink: 'font-medium text-warning' },
  silent: { mark: CircleAlertIcon, ink: 'font-medium text-destructive' },
}
const line = computed(() => {
  if (props.stopping) return { ...STOPPED, says: W.ended.stopping }
  const says = endedLine(props.ended, props.side === 'agent')
  return says === null ? null : { ...LOOKS[props.ended!], says }
})
</script>

<template>
  <p v-if="line" data-testid="reply-ended" :data-state="stopping ? 'stopping' : ended" class="px-1 text-sm" :class="[line.ink, side === 'user' && 'text-right']">
    <component :is="line.mark" class="mr-1 inline size-icon-sm align-text-bottom" aria-hidden="true" />{{ line.says }}
  </p>
</template>
