<script setup lang="ts">
// ConversationFacts: what the conversation runs on, in the row under
// MessageComposer's text: the model, as a menu that chooses it, then the
// context and the week's usage, as two rings. From half the context its
// ring is amber, as "Update now" is at the top.
import { computed } from 'vue'
import { store } from '../app'
import { contextHalf, contextReading } from '../lib/context'
import { menuChoices, menuValue, modelName } from '../lib/models'
import { W } from '../lib/words'
import MeterRing from './MeterRing.vue'
import ModelMenu from './ModelMenu.vue'

// The week's usage, in percent. The server does not report it yet.
const WEEK_USAGE = 24

const state = store.state
const context = computed(() => contextReading(state.context))
const half = computed(() => contextHalf(state.context))
const choices = computed(() => (state.models ? menuChoices(state.models) : []))
const chosen = computed(() => menuValue(state.models?.chosen ?? null))

function choose(value: string) {
  void store.chooseModel(modelName(value))
}
</script>

<template>
  <div data-testid="conversation-facts" class="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-0.5">
    <ModelMenu v-if="state.model" :model="state.model" :choices="choices" :chosen="chosen" @choose="choose" />
    <MeterRing data-testid="context-ring" :label="W.top.context" v-bind="context" :warn="half" />
    <MeterRing data-testid="usage-ring" :label="W.top.usage" :value="WEEK_USAGE" :says="W.context.share(WEEK_USAGE)" />
  </div>
</template>
