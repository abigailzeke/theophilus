<script setup lang="ts">
// JumpToLatest: the way back to the latest message, while `shown`. A round
// button with a down arrow, on the raised surface in a control's edge, the
// edge the box wears, so that its circle reads over any tile, centred a
// small step above the conversation's foot. It stands in the
// conversation's scroller, after the messages, held to the scroller's foot
// and taking no room, so it moves with the foot as the box grows or a
// phone's keyboard opens. It fades and grows in and out as the kit's menu
// does, at once under reduced motion, and is announced neither way.
//
// A press emits `jump`. The button then goes, so when it had the focus the
// focus moves to the control before it, as Shift+Tab would move it, which
// is the latest message's own as a rule: never to the box, after it, where
// it would open a phone's keyboard.
import { ArrowDownIcon } from '@lucide/vue'
import { Button } from '@/components/ui/button'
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
  <Transition
    enter-active-class="animate-in fade-in-0 zoom-in-98 duration-base ease-standard motion-reduce:animate-none motion-reduce:duration-0"
    leave-active-class="pointer-events-none animate-out fade-out-0 zoom-out-98 duration-base ease-standard motion-reduce:animate-none motion-reduce:duration-0"
  >
    <div v-if="shown" data-testid="jump-to-latest" class="sticky bottom-0 z-1 flex h-0 items-end justify-center">
      <Button data-testid="jump-to-latest-button" variant="outline" size="round" type="button" class="mb-2 before:border-input before:bg-popover before:shadow-card" :title="W.conversation.latest" @click="jump">
        <ArrowDownIcon :stroke-width="1.75" />
        <span class="sr-only">{{ W.conversation.latest }}</span>
      </Button>
    </div>
  </Transition>
</template>
