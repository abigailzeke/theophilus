<script setup lang="ts">
// PauseSwitch: the setting "Pause between messages", in Settings' Agent
// section: whether a reply's bubbles are drawn one at a time (lib/pace.ts).
// It is the user's own, kept by the server and the same on every device,
// and the store holds it with the names, so the conversation and this
// switch read one value.
//
// A press moves the switch at once, to the choice being saved, and holds it
// there, aria-busy and never disabled, so it keeps the focus. Then it shows
// what the server holds: the choice, or, after a refusal or a lost answer,
// what a new read of it gives, with the reason under it.
import { computed, ref } from 'vue'
import { Field, FieldDescription, FieldError } from '@/components/ui/field'
import { Switch } from '@/components/ui/switch'
import { api, store } from '../app'
import { refusalWords } from '../lib/settings-refusal'
import { W } from '../lib/words'

// The choice being saved, or null while none is.
const saving = ref<boolean | null>(null)
const sentence = ref<string | null>(null)
const on = computed(() => saving.value ?? store.state.names?.paced_bubbles ?? false)

async function choose(choice: boolean) {
  saving.value = choice
  sentence.value = null
  const result = await api.pacedBubbles(choice)
  if (result.ok) store.pacedChanged(result.data.paced_bubbles)
  else {
    const read = await store.readNames()
    sentence.value = read && result.kind === 'unreachable' ? W.settings.reread : refusalWords(result)
  }
  saving.value = null
}
</script>

<template>
  <Field data-testid="pause">
    <Switch
      id="paced-bubbles"
      :model-value="on"
      aria-describedby="paced-bubbles-says"
      :aria-disabled="saving !== null ? 'true' : undefined"
      :aria-busy="saving !== null ? 'true' : undefined"
      @update:model-value="choose"
    >
      {{ W.settings.pause }}<template #state>{{ on ? W.settings.on : W.settings.off }}</template>
    </Switch>
    <FieldDescription id="paced-bubbles-says" data-testid="settings-says">{{ W.settings.pauseSays }}</FieldDescription>
    <FieldError v-if="sentence">{{ sentence }}</FieldError>
  </Field>
</template>
