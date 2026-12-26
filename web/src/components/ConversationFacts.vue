<script setup lang="ts">
// ConversationFacts: what the conversation runs on, in the row under
// MessageComposer's text, or under UpdateQuestion in its place: the model,
// as a menu that chooses it and opens above `reference`. A choice of model
// that could not be saved says so on a line of its own.
import { computed } from 'vue'
import { FieldError } from '@/components/ui/field'
import { store } from '../app'
import { menuChoices, menuValue, modelName } from '../lib/models'
import ModelMenu from './ModelMenu.vue'

const props = defineProps<{ reference?: HTMLElement | null }>()

const state = store.state
const choices = computed(() => (state.models ? menuChoices(state.models) : []))
const chosen = computed(() => menuValue(state.models?.chosen ?? null))

function choose(value: string) {
  void store.chooseModel(modelName(value))
}
</script>

<template>
  <div data-testid="conversation-facts" class="flex min-w-0 flex-1 flex-wrap items-center">
    <ModelMenu v-if="state.model" :model="state.model" :choices="choices" :chosen="chosen" :reference="props.reference" @choose="choose" />
    <FieldError v-if="state.modelSentence" data-testid="model-sentence" class="basis-full px-3 pb-1">{{ state.modelSentence }}</FieldError>
  </div>
</template>
