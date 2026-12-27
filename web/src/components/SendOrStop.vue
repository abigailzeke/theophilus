<script setup lang="ts">
// SendOrStop: the one control at the end of the message box's row. It is
// Send, an arrow on the green, held until there is something to send
// (`canSend`), and what sends is the form's own submit, which the box answers.
// While a reply can be stopped (`replying`) it is Stop, a square on the pale
// green, in the same place, since Send could do nothing then: pressed, it says
// `stop`, and it is held from then on, with a ring turning round its square,
// until the reply has ended (`stopping`).
//
// It is one button all the while, so that the focus stays on it as it changes,
// and so it is held by aria-disabled, never by disabled. A press that was meant
// for the one is never taken by the other: as it changes, its first moments
// begin (ui/first-moments), in which it takes none, by a key either. So the
// second press of a double one on Send stops no reply, and a press on Stop as
// the reply ends by itself sends no draft.
//
// The keyboard gives it the focus as it does any control. A press by a pointer or
// a finger leaves that where it was, so that whoever was writing writes on where
// the caret stood: here, the next space would press what the control has become.
// What moves the focus is the mousedown, which a browser makes of a tap too, as
// the finger is lifted.
//
// Its marks are measured by its own target and not by the text, so that each
// stays in its disc, and the ring in the button, in text of any size.
import { ArrowUpIcon, SquareIcon } from '@lucide/vue'
import { watch } from 'vue'
import { Button } from '@/components/ui/button'
import { useFirstMoments } from '@/components/ui/first-moments'
import { Spinner } from '@/components/ui/spinner'
import { W } from '../lib/words'

const props = defineProps<{ canSend: boolean; replying: boolean; stopping: boolean }>()
const emit = defineEmits<{ stop: [] }>()

const { begin, guard } = useFirstMoments({ keys: true })
watch(() => props.replying, begin, { flush: 'sync' })

const MARK = 'col-start-1 row-start-1 transition-[opacity,scale] duration-fast motion-reduce:transition-none'
const AWAY = 'scale-50 opacity-0'
// Stop's face, at rest and under a press. Its pale fill is too near the glass it
// stands on, whatever passes, so its edge is what holds 3 to 1 there. Held, its
// fill is the kit's own, with the square and the ring in Stop's ink, and the ring
// is the edge.
const STOP =
  'text-primary-text aria-disabled:text-primary-text before:border-primary-text/65 before:bg-primary-subtle hover:not-aria-disabled:before:bg-niche-bottom active:not-aria-disabled:before:bg-niche-bottom dark:hover:not-aria-disabled:before:bg-primary dark:active:not-aria-disabled:before:bg-primary-hover'
</script>

<template>
  <Button
    v-bind="guard"
    data-testid="composer-send"
    :data-state="replying ? (stopping ? 'stopping' : 'stop') : 'send'"
    :type="replying ? 'button' : 'submit'"
    size="round"
    :class="['grid place-items-center', replying && STOP]"
    :title="replying ? W.composer.stop : W.composer.send"
    :aria-disabled="(replying ? stopping : !canSend) ? 'true' : undefined"
    :aria-busy="stopping ? 'true' : undefined"
    @mousedown.prevent
    @click="replying && emit('stop')"
  >
    <!-- The ring is the face's own edge. -->
    <span v-if="stopping" class="absolute inset-0"><Spinner class="size-target stroke-1 [--color-meter-track:transparent] [--color-meter:currentcolor]" /></span>
    <ArrowUpIcon :class="[MARK, 'size-mark', replying && AWAY]" />
    <SquareIcon :class="[MARK, 'size-[calc(var(--spacing-target)*7/22)] fill-current', !replying && AWAY]" />
    <span class="sr-only">{{ replying ? W.composer.stop : W.composer.send }}</span>
  </Button>
</template>
