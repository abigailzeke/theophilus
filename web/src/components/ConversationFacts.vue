<script setup lang="ts">
// ConversationFacts: what the conversation runs on, in the row under
// MessageComposer's text, or under UpdateQuestion in its place: the model,
// as a menu that chooses it and opens above `reference`, then the context
// as a ring and, where the provider reports it, the week's usage as a ring
// of the same design, empty while there is no reading. They wrap to a
// second line before anything overflows. From half the context its ring is
// amber, as "Update now" is at the top. A choice of model that could not be
// saved says so on a line of its own.
import { computed } from 'vue'
import { FieldError } from '@/components/ui/field'
import { store } from '../app'
import { useNow } from '../lib/clock'
import { contextHalf, contextReading } from '../lib/context'
import { menuChoices, menuValue, modelName } from '../lib/models'
import { usageReading } from '../lib/usage'
import { W } from '../lib/words'
import MeterRing from './MeterRing.vue'
import ModelMenu from './ModelMenu.vue'

const props = defineProps<{ reference?: HTMLElement | null }>()

const state = store.state
const context = computed(() => contextReading(state.context))
const half = computed(() => contextHalf(state.context))
const choices = computed(() => (state.models ? menuChoices(state.models) : []))
const chosen = computed(() => menuValue(state.models?.chosen ?? null))

// Read every 30 seconds, so the week's ring empties once its reset passes.
const now = useNow()
const usage = computed(() => usageReading(store.drawnPercent(now.value)))

function choose(value: string) {
  void store.chooseModel(modelName(value))
}
</script>

<template>
  <div data-testid="conversation-facts" class="flex min-w-0 flex-1 flex-wrap items-center gap-x-2">
    <!-- The model's pill draws its own room after it, in place of the gap. -->
    <ModelMenu v-if="state.model" class="-mr-2" :model="state.model" :choices="choices" :chosen="chosen" :reference="props.reference" @choose="choose" />
    <MeterRing data-testid="context-ring" :label="W.top.context" v-bind="context" :warn="half" />
    <MeterRing v-if="state.reportsUsage" data-testid="usage-ring" :label="W.top.usage" :name="W.top.usageName" v-bind="usage" />
    <FieldError v-if="state.modelSentence" data-testid="model-sentence" class="basis-full px-3 pb-1">{{ state.modelSentence }}</FieldError>
  </div>
</template>
