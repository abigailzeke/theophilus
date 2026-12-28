<script setup lang="ts">
// ConversationFacts: what the conversation runs on, in the row under
// MessageComposer's text: the model, as a menu that chooses it and opens above
// `reference`. That a choice of model could not be saved is the box's to say.
import { computed } from 'vue'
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
  <div data-testid="conversation-facts" class="flex min-w-0 flex-1">
    <ModelMenu v-if="state.model" :model="state.model" :choices="choices" :chosen="chosen" :reference="props.reference" @choose="choose" />
  </div>
</template>
