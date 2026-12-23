<script setup lang="ts">
// ConversationTop: the top of the conversation, in one row:
// - the agent's round portrait, a button that opens the agent's dialog;
// - its name, cut with an ellipsis when too long, and the memory line
//   under it. The line says when the memory was last updated and when it
//   next is, counted on this device and kept current while the page is
//   open, each short for the eye and long for a screen reader; on a wide
//   screen the two stand on one line;
// - "Update now", a round button with a circular arrow, named by its text;
// - the folder button, named Files, which opens the Files view;
// - the gear button, named Settings.
// The name with the memory line stands in a Bubble, and each button after
// it in one of its own, over the conversation passing beneath the top; the
// portrait is its own ground, and stands in none. A sentence saying an
// update could not be made is a band below the row. The model and context
// are shown in MessageComposer, by ConversationFacts.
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
// written on any device. From half the context, "Update now" is amber like
// the context's ring. The memory line then asks for an update in place of
// when the next is due, except while an update is running.
import { CircleAlertIcon, FolderIcon, RotateCwIcon, SettingsIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Bubble } from '@/components/ui/bubble'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { store } from '../app'
import { useNow } from '../lib/clock'
import { contextHalf } from '../lib/context'
import { memoryLine, updateHeld, updating, type MemoryLine } from '../lib/top'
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
// Half the context, as its ring reads it: "Update now" turns amber, and
// the memory line asks for an update.
const half = computed(() => contextHalf(state.context))
const line = computed<MemoryLine | null>(() => {
  if (state.memory) return memoryLine(state.memory, now.value, { working: working.value, half: half.value })
  return working.value ? { lead: W.top.updating, ago: null, next: null, asks: false } : null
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
  <div data-testid="conversation-top" :data-state="half ? 'half' : undefined" class="flex flex-wrap items-center gap-x-3">
    <Button id="open-agent" variant="ghost" size="figure" class="-m-0.5" aria-haspopup="dialog" :aria-label="W.header.openAgent" @click="emit('openAgent')"><AgentPortrait :name="agent" size="top" /></Button>
    <div data-testid="who-text" class="min-w-0 flex-1">
      <Bubble holds="words">
        <span data-testid="who-name" class="block truncate text-base/5 font-semibold"><bdi>{{ agent }}</bdi></span>
        <p v-if="line" class="text-xs text-foreground wrap-anywhere">
          <span data-testid="memory-last" class="block md:inline"
            ><Spinner v-if="working" class="mr-1 inline align-text-bottom" />{{ line.lead
            }}<template v-if="line.ago">{{ ' ' }}<b class="font-medium text-foreground"><TwoForms v-bind="line.ago" /></b></template></span
          >
          <!-- A space between the two, which a screen reader and a copy keep,
               and a dot after it on a wide screen, where they share a line. -->
          <template v-if="line.next">{{ ' ' }}</template>
          <span
            v-if="line.next"
            data-testid="memory-next"
            :data-state="line.asks ? 'half' : undefined"
            class="block md:inline md:before:mr-1.5 md:before:ml-0.5 md:before:content-['·']"
          >
            <TwoForms v-bind="line.next" />
          </span>
        </p>
      </Bubble>
    </div>
    <div class="flex items-center">
      <Bubble v-if="something && !working" holds="control">
        <Button
          id="update-now"
          size="round"
          :class="half && !held && 'text-warning before:border-warning hover:text-warning'"
          :title="W.top.updateNow"
          :aria-disabled="held ? 'true' : undefined"
          aria-controls="update-question"
          @click="update"
        >
          <RotateCwIcon />
          <span class="sr-only">{{ W.top.updateNow }}</span>
        </Button>
      </Bubble>
      <Bubble holds="control">
        <Button id="open-files" size="round" :aria-label="W.header.openFiles" @click="emit('openFiles')">
          <FolderIcon />
        </Button>
      </Bubble>
      <Bubble holds="control">
        <Button id="open-settings" size="round" :aria-label="W.header.openSettings" @click="emit('openSettings')">
          <SettingsIcon />
        </Button>
      </Bubble>
    </div>
    <p class="sr-only" role="status">{{ working ? W.top.updating : '' }}</p>
    <div v-if="state.newSessionSentence" class="basis-full">
      <Alert data-testid="memory-sentence" variant="destructive" role="alert" class="mt-2 mr-2 w-auto md:mx-auto md:w-full md:max-w-column">
        <CircleAlertIcon />
        <AlertDescription>{{ state.newSessionSentence }}</AlertDescription>
      </Alert>
    </div>
  </div>
</template>
