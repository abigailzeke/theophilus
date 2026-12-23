<script setup lang="ts">
// ConversationTop: the top of the conversation, in one row:
// - the agent, a button that opens the agent's dialog: its round portrait,
//   its name, cut with an ellipsis when too long, and the memory line under
//   it. The line says when the memory was last updated and when it next is,
//   counted on this device and kept current while the page is open, each
//   short for the eye and long for a screen reader. The first of the two
//   stands alone where there is no room for both. To a screen reader the
//   button's name is what it opens and the agent's name, "Agent profile:
//   Rowan", and the line is its description;
// - "Update now", a round button with a circular arrow, named by its text;
// - the folder button, named Files, which opens the Files view;
// - the gear button, named Settings.
// The row is two capsules of Glass over the conversation passing beneath the
// top: the first is one button, the portrait with the name and the line, and
// the second holds the buttons after it side by side. On a phone the row
// stands at the conversation's own side margin (SIDES), so that a capsule's
// outer edge and a message's are in line. A sentence saying an update
// could not be made is a band below the row. The model and context are
// shown in MessageComposer, by ConversationFacts.
//
// The memory line shows the latest update's state: done (counted from the
// latest successful update), running, with a spinner before its words, or
// failed, when the conversation's own line offers Retry.
//
// "Update now" is drawn only when there is something to update, and not
// while an update is running. Something to update is a user message in
// the open session, which holds every message since the last update. It
// asks for confirmation first, in UpdateQuestion, which takes
// MessageComposer's place. It is held, and says so, while a reply is being
// written on any device. From half the context, "Update now" is filled with
// amber, as the context's ring is drawn in it, and the memory line says that
// an update is due and when the last was, but while an update is running or
// the latest one failed.
import { CircleAlertIcon, FolderIcon, RotateCwIcon, SettingsIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Glass } from '@/components/ui/glass'
import { Spinner } from '@/components/ui/spinner'
import { store } from '../app'
import { useNow } from '../lib/clock'
import { contextHalf } from '../lib/context'
import { UPDATING, memoryLine, updateHeld, updating, type MemoryLine } from '../lib/top'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import TwoForms from './TwoForms'

const emit = defineEmits<{ openAgent: []; openSettings: []; openFiles: []; update: [] }>()

const state = store.state
const agent = computed(() => state.names?.agent ?? '')

// Read every 30 seconds, so "6h ago" and "in 3h" stay current.
const now = useNow()

// An update running, per the server or on this device.
const working = computed(() => updating(state.memory, state.wrapping))
// Half the context, as its ring reads it: "Update now" is filled with
// amber, and the memory line says that an update is due.
const half = computed(() => contextHalf(state.context))
const line = computed<MemoryLine | null>(() => {
  if (state.memory) return memoryLine(state.memory, now.value, { working: working.value, half: half.value })
  return working.value ? UPDATING : null
})
// A first half that names the memory is drawn by its long form where the
// agent's place has the room the theme says it needs, and the second half
// after the first where that place has the room for the two: the most where
// the first names the memory, less where a time in either is a wide one, in
// minutes or months, "44m", or an hour of the day, and the least where both
// count in hours or days.
const NAMED = { short: '@named/agent:hidden', long: '@named/agent:not-sr-only @named/agent:select-auto' }
const both = computed(() => {
  if (line.value?.named) return '@both-named/agent:not-sr-only'
  const drawn = `${line.value?.first.short} ${line.value?.second?.short}`
  return /\dm|\d:/.test(drawn) ? '@both-wide/agent:not-sr-only' : '@both-times/agent:not-sr-only'
})

// Something to update: a user message since the memory was last updated,
// which can only be in the open session.
const something = computed(() => state.server.some((message) => message.sender === 'user') || state.pending.length > 0)
const held = computed(() => updateHeld(state))

// The conversation's side margin on a phone, less the room the App's top
// keeps at its own sides, neither less than the device's safe area. A phone
// of 320 points keeps the top's own, since its words need the room; and on
// a wide screen the messages stand in a column that the top does not
// follow.
const SIDES = [
  'max-md:min-[22rem]:ml-[calc(max(--spacing(4),env(safe-area-inset-left))-max(--spacing(2.5),env(safe-area-inset-left)))]',
  'max-md:min-[22rem]:mr-[calc(max(--spacing(4),env(safe-area-inset-right))-max(--spacing(2.5),env(safe-area-inset-right)))]',
]

function update() {
  if (held.value) return
  emit('update')
}
</script>

<template>
  <div data-testid="conversation-top" :data-state="half ? 'half' : undefined" class="flex flex-wrap items-center gap-x-1" :class="SIDES">
    <div class="@container/agent min-w-0 flex-1">
      <Glass>
        <Button id="open-agent" class="min-w-0 shrink justify-start gap-1.25 pr-2 pl-1 text-left font-normal" aria-haspopup="dialog" aria-labelledby="open-agent-says open-agent-name" :aria-describedby="line ? 'open-agent-line' : undefined" @click="emit('openAgent')">
          <AgentPortrait :name="agent" size="top" />
          <span data-testid="who-text" class="min-w-0">
            <span id="open-agent-says" class="sr-only">{{ W.header.openAgent }}: </span>
            <span id="open-agent-name" data-testid="who-name" class="block truncate text-base/5 font-semibold"><bdi>{{ agent }}</bdi></span>
            <!-- One line, of two halves, and 4 more of the capsule's room
                 after them. What has no room beside what is before it falls
                 below the line, whole, and is not seen: those 4 first, and
                 then the second half, which leaves by itself where the
                 agent's place is too narrow for both. The first is cut with
                 an ellipsis only where large text leaves it no room. -->
            <span v-if="line" id="open-agent-line" data-testid="memory-line" class="flex h-4 flex-wrap overflow-hidden text-xs tracking-tight after:w-1 after:content-['']">
              <span data-testid="memory-last" class="max-w-full truncate"><Spinner v-if="working" class="mr-1 inline align-text-bottom" /><TwoForms v-bind="line.first" :whole="line.named && NAMED" /></span>
              <span v-if="line.second" data-testid="memory-next" class="sr-only before:mx-0.75 before:content-['·']" :class="both"><TwoForms v-bind="line.second" /></span>
            </span>
          </span>
        </Button>
      </Glass>
    </div>
    <Glass class="flex-none">
      <Button
        v-if="something && !working"
        id="update-now"
        size="round"
        :class="half && !held && 'text-warning-fill-foreground before:bg-warning-fill hover:text-warning-fill-foreground hover:before:bg-warning-fill focus-visible:text-warning active:text-warning-fill-foreground active:before:bg-warning-fill'"
        :title="W.top.updateNow"
        :aria-disabled="held ? 'true' : undefined"
        aria-controls="update-question"
        @click="update"
      >
        <RotateCwIcon />
        <span class="sr-only">{{ W.top.updateNow }}</span>
      </Button>
      <Button id="open-files" size="round" :aria-label="W.header.openFiles" @click="emit('openFiles')">
        <FolderIcon />
      </Button>
      <Button id="open-settings" size="round" :aria-label="W.header.openSettings" @click="emit('openSettings')">
        <SettingsIcon />
      </Button>
    </Glass>
    <p class="sr-only" role="status">{{ working ? W.top.running : '' }}</p>
    <div v-if="state.newSessionSentence" class="basis-full">
      <Alert data-testid="memory-sentence" variant="destructive" role="alert" class="mt-2 md:mx-auto md:w-full md:max-w-column">
        <CircleAlertIcon />
        <AlertDescription>{{ state.newSessionSentence }}</AlertDescription>
      </Alert>
    </div>
  </div>
</template>
