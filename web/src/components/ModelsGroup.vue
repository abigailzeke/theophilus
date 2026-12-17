<script setup lang="ts">
// ModelsGroup: the Models group in Settings' Agent section. One row for
// the conversation and one for memory updates, each with its line and a
// select of the models that may be chosen, labelled as the server gives
// them. The user's choice is selected, and "Default" names this
// deployment's default model when the server gives it. Under each select:
// the model the role last ran on, once it has run, and, when the row runs
// on Fable, that Fable may be billed to usage credits.
//
// A change is saved at once, with the group's own saving, saved and failed
// states. A failed save reads the models again, since the server may have
// applied the change before its answer was lost. The models are read each
// time the group is shown, and again on a settings notice from any
// device.
import { onMounted, ref, watch } from 'vue'
import { api } from '../app'
import type { ModelRole, Result } from '../lib/api'
import { defaultLabel, onFable, shapeModels } from '../lib/models'
import { W } from '../lib/words'

const props = defineProps<{ noticed?: number }>()

// Each shown role's label and line.
const ROLE_WORDS: Record<string, { label: string; says: string }> = {
  conversation: { label: W.settings.modelsConversation, says: W.settings.modelsConversationSays },
  memory: { label: W.settings.modelsMemory, says: W.settings.modelsMemorySays },
}
// The select value for "Default", which has no name. No model name is
// empty, so it cannot clash.
const DEFAULT = ''

const roles = ref<ModelRole[]>([])
const loaded = ref(false)
const reading = ref(true)
const sentence = ref<string | null>(null)
// The role being saved, the role last saved, and a role's failure to save.
const saving = ref<string | null>(null)
const saved = ref<string | null>(null)
const failed = ref<Record<string, string>>({})

function readFailure(result: Exclude<Result<unknown>, { ok: true }>): string {
  if (result.kind === 'unreachable') return W.settings.modelsReadUnreachable
  if (result.error === 'settings_unreadable') return W.settings.modelsReadUnreadable
  return W.settings.modelsReadFailed
}

function saveFailure(result: Exclude<Result<unknown>, { ok: true }>): string {
  if (result.kind === 'unreachable') return W.settings.modelsSaveUnreachable
  if (result.error === 'settings_unreadable') return W.settings.modelsSaveUnreadable
  if (result.error === 'unknown_model') return W.settings.modelsUnknown
  return W.settings.modelsSaveFailed
}

// Reads the models from the server and shows them. Returns whether the
// read succeeded.
async function read(): Promise<boolean> {
  reading.value = true
  const result = await api.models()
  reading.value = false
  if (!result.ok) {
    sentence.value = readFailure(result)
    return false
  }
  roles.value = shapeModels(result.data)
  loaded.value = true
  sentence.value = null
  return true
}

const selected = (role: ModelRole) => role.chosen ?? DEFAULT
// A model set by hand in the settings file that is not one of the role's
// choices. It is shown as it is.
const handSet = (role: ModelRole) => role.chosen !== null && !role.choices.some((choice) => choice.name === role.chosen)
const describedBy = (role: ModelRole) =>
  [`model-${role.role}-says`, role.last_used !== null ? `model-${role.role}-last` : null, onFable(role) ? `model-${role.role}-fable` : null]
    .filter((each) => each !== null)
    .join(' ')

async function choose(role: ModelRole, event: Event) {
  const select = event.target as HTMLSelectElement
  if (saving.value !== null) {
    select.value = selected(role)
    return
  }
  const model = select.value === DEFAULT ? null : select.value
  saving.value = role.role
  saved.value = null
  failed.value = {}
  const result = await api.setModel(role.role, model)
  saving.value = null
  if (result.ok) {
    roles.value = shapeModels(result.data)
    saved.value = role.role
    return
  }
  failed.value = { [role.role]: saveFailure(result) }
  await read()
  // Reset the select to what the server holds: from the new read if it
  // succeeded, otherwise as held before.
  const now = roles.value.find((each) => each.role === role.role)
  select.value = now ? selected(now) : selected(role)
}

onMounted(read)
// Reads the models again on a settings notice from any device, except
// while this device's own choice is being saved.
watch(
  () => props.noticed,
  () => {
    if (saving.value === null) void read()
  },
)
</script>

<template>
  <section data-testid="models-group" class="settings-group models" aria-labelledby="settings-models">
    <h3 id="settings-models" data-testid="settings-sub" class="settings-sub">{{ W.settings.modelsHeading }}</h3>
    <p v-if="reading && !loaded" data-testid="settings-says" class="settings-says" role="status">{{ W.settings.reading }}</p>
    <p v-if="sentence" class="form-error" role="alert">{{ sentence }}</p>
    <div v-for="role in roles" :key="role.role" data-testid="model-row" class="model-row">
      <label class="model-label" :for="`model-${role.role}`">{{ ROLE_WORDS[role.role]?.label ?? role.role }}</label>
      <p :id="`model-${role.role}-says`" data-testid="settings-says" class="settings-says">{{ ROLE_WORDS[role.role]?.says ?? '' }}</p>
      <select
        :id="`model-${role.role}`"
        class="model-select"
        :value="selected(role)"
        :aria-describedby="describedBy(role)"
        :aria-busy="saving === role.role ? 'true' : undefined"
        @change="choose(role, $event)"
      >
        <option v-for="choice in role.choices" :key="choice.name ?? DEFAULT" :value="choice.name ?? DEFAULT">
          {{ choice.name === null ? defaultLabel(role) : choice.label }}
        </option>
        <option v-if="handSet(role)" :value="role.chosen ?? DEFAULT">{{ role.chosen }}</option>
      </select>
      <p v-if="role.last_used !== null" :id="`model-${role.role}-last`" data-testid="model-last" class="model-last">{{ W.settings.modelsLastUsed(role.last_used) }}</p>
      <p v-if="onFable(role)" :id="`model-${role.role}-fable`" data-testid="model-fable" class="model-fable">{{ W.settings.modelsFable }}</p>
      <p v-if="saving === role.role" data-testid="model-state" class="model-state" role="status">{{ W.settings.modelsSaving }}</p>
      <p v-else-if="saved === role.role" data-testid="model-state" class="model-state" role="status">{{ W.settings.modelsSaved }}</p>
      <p v-if="failed[role.role]" class="form-error" role="alert">{{ failed[role.role] }}</p>
    </div>
    <p v-if="roles.length" data-testid="models-takes-effect" class="settings-says models-takes-effect">{{ W.settings.modelsTakesEffect }}</p>
  </section>
</template>
