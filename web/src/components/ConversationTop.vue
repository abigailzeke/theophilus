<script setup lang="ts">
// ConversationTop: the top of the conversation, in one row:
// - the agent's round portrait;
// - its name, cut with an ellipsis when too long, and the memory line
//   under it. The line says when the memory was last updated and when it
//   next is, counted on this device and kept current while the page is
//   open;
// - "Update now", a round button with a circular arrow, named by its text;
// - the gear button, named Settings.
// A sentence saying an update could not be made takes its own row below.
// The model and context are shown in MessageComposer, by
// ConversationFacts.
//
// The memory line shows the latest update's state: done (counted from the
// latest successful update), running, or failed, when the conversation's
// own line offers Retry.
//
// "Update now" is drawn only when there is something to update, and not
// while an update is running. Something to update is a user message in
// the open session, which holds every message since the last update. It
// asks for confirmation first, in UpdateQuestion, which takes
// MessageComposer's place. It is held, and says so, while a reply is being
// written on any device. From half the context, "Update now" is amber like
// the context bar. The memory line then asks for an update in place of
// when the next is due, except while an update is running.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { store } from '../app'
import { contextHalf } from '../lib/context'
import { memoryLine, updateHeld, updating, type MemoryLine } from '../lib/top'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'

const emit = defineEmits<{ openSettings: []; update: [] }>()

const state = store.state
const agent = computed(() => state.names?.agent ?? '')

// The device's clock, read every 30 seconds, so "6 h ago" and the next
// update stay current while the page is open.
const now = ref(new Date())
let ticking = 0
onMounted(() => {
  ticking = window.setInterval(() => {
    now.value = new Date()
  }, 30000)
})
onBeforeUnmount(() => window.clearInterval(ticking))

// An update running, per the server or on this device.
const working = computed(() => updating(state.memory, state.wrapping))
// Half the context, as the bar reads it: "Update now" turns amber, and the
// memory line asks for an update.
const half = computed(() => contextHalf(state.context))
const line = computed<MemoryLine | null>(() => {
  if (state.memory) return memoryLine(state.memory, now.value, { working: working.value, half: half.value })
  return working.value ? { lead: W.top.updating, ago: null, next: '', asks: false } : null
})

// Something to update: a user message since the memory was last updated,
// which can only be in the open session.
const something = computed(() => state.server.some((message) => message.sender === 'user') || state.pending.length > 0)
const held = computed(() => updateHeld(state))

function update() {
  if (held.value) return
  emit('update')
}
</script>

<template>
  <div data-testid="conversation-top" :data-state="half ? 'half' : undefined" class="who" :class="{ 'context-half': half }">
    <AgentPortrait :name="agent" size="top" />
    <div data-testid="who-text" class="who-text">
      <span data-testid="who-name" class="who-name"><bdi>{{ agent }}</bdi></span>
      <p v-if="line" class="memory-says">
        <span data-testid="memory-last" class="memory-last">{{ line.lead }}<template v-if="line.ago">{{ ' ' }}<b>{{ line.ago }}</b></template></span>
        <span v-if="line.next" data-testid="memory-next" :data-state="line.asks ? 'half' : undefined" class="memory-next" :class="{ 'memory-half': line.asks }">{{ line.next }}</span>
      </p>
    </div>
    <div class="who-actions">
      <button
        v-if="something && !working"
        id="update-now"
        data-variant="outline" class="button round memory-update"
        type="button"
        :title="W.top.updateNow"
        :aria-disabled="held ? 'true' : undefined"
        aria-controls="update-question"
        @click="update"
      >
        <svg class="round-icon" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
          <path d="M19 12 A7 7 0 1 1 12 5 M9.5 2.5 L12 5 L9.5 7.5" />
        </svg>
        <span class="visually-hidden">{{ W.top.updateNow }}</span>
      </button>
      <button id="open-settings" class="gear" type="button" :aria-label="W.header.openSettings" @click="emit('openSettings')">
        <svg class="gear-icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false">
          <path
            d="M10.03 4.66 L10.23 1.95 L13.77 1.95 L13.97 4.66 A7.6 7.6 0 0 1 15.80 5.42 L17.85 3.64 L20.36 6.15 L18.58 8.20 A7.6 7.6 0 0 1 19.34 10.03 L22.05 10.23 L22.05 13.77 L19.34 13.97 A7.6 7.6 0 0 1 18.58 15.80 L20.36 17.85 L17.85 20.36 L15.80 18.58 A7.6 7.6 0 0 1 13.97 19.34 L13.77 22.05 L10.23 22.05 L10.03 19.34 A7.6 7.6 0 0 1 8.20 18.58 L6.15 20.36 L3.64 17.85 L5.42 15.80 A7.6 7.6 0 0 1 4.66 13.97 L1.95 13.77 L1.95 10.23 L4.66 10.03 A7.6 7.6 0 0 1 5.42 8.20 L3.64 6.15 L6.15 3.64 L8.20 5.42 A7.6 7.6 0 0 1 10.03 4.66 Z"
          />
          <circle cx="12" cy="12" r="3.2" />
        </svg>
      </button>
    </div>
    <p class="visually-hidden" role="status">{{ working ? W.top.updating : '' }}</p>
    <p v-if="state.newSessionSentence" data-testid="memory-sentence" class="memory-sentence" role="alert">{{ state.newSessionSentence }}</p>
  </div>
</template>
