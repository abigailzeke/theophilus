<script setup lang="ts">
// JumpToLatest: the way back to the latest message, while `shown`. A round
// button with a down arrow in a circle of the kit's Glass, as the top's
// controls stand in theirs, so that its arrow reads over any tile, centred a
// small step above the conversation's foot. It stands in the
// conversation's scroller, after the messages, held to the scroller's foot
// and taking no room, so it moves with the foot as the box grows or a
// phone's keyboard opens. The glass itself fades and grows in and out, as
// the kit's menu does, at once under reduced motion, and is announced
// neither way: a part that fades round a glass would keep it from what is
// beneath it until it had come.
//
// A press emits `jump`. The button then goes, so when it had the focus the
// focus moves to the control before it, as Shift+Tab would move it, which
// is the latest message's own as a rule: never to the box, after it, where
// it would open a phone's keyboard.
import { ArrowDownIcon } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Glass } from '@/components/ui/glass'
import { W } from '../lib/words'

defineProps<{ shown: boolean }>()
const emit = defineEmits<{ jump: [] }>()

// What Tab can reach, where it is drawn.
const CONTROLS = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]'

// The control Shift+Tab reaches from the button: the one drawn before it
// in the page's order.
function controlBefore(button: HTMLElement): HTMLElement | undefined {
  const reached = [...document.querySelectorAll<HTMLElement>(CONTROLS)].filter((each) => each === button || (each.tabIndex >= 0 && each.checkVisibility?.() !== false))
  return reached[reached.indexOf(button) - 1]
}

function jump(event: MouseEvent) {
  const button = event.currentTarget as HTMLElement
  if (document.activeElement === button) controlBefore(button)?.focus({ preventScroll: true })
  emit('jump')
}
</script>

<template>
  <div class="sticky bottom-0 z-1 flex h-0 items-end justify-center">
    <Transition
      enter-active-class="animate-in fade-in-0 zoom-in-98 duration-base ease-standard motion-reduce:animate-none motion-reduce:duration-0"
      leave-active-class="pointer-events-none animate-out fade-out-0 zoom-out-98 duration-base ease-standard motion-reduce:animate-none motion-reduce:duration-0"
    >
      <Glass v-if="shown" data-testid="jump-to-latest" class="mb-2">
        <Button data-testid="jump-to-latest-button" size="round" type="button" :title="W.conversation.latest" @click="jump">
          <ArrowDownIcon />
          <span class="sr-only">{{ W.conversation.latest }}</span>
        </Button>
      </Glass>
    </Transition>
  </div>
</template>
