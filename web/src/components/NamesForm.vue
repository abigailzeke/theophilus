<script setup lang="ts">
// NamesForm: the first start. The agent's and the user's names are
// confirmed together, under the agent's portrait, whose initial follows
// the agent's name as it is typed. The agent's photo may be chosen here,
// and the round frame then shows it. Under the title: what the names are
// for, and that they are final. Each field starts empty, with an example
// as a dim placeholder, which is never a value. Continue sends only what
// was typed. With a field left empty it sends nothing, says so beside that
// field, and focuses it. A refusal is shown beside the field it is about.
import { nextTick, ref } from 'vue'
import { store } from '../app'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import PhotoControl from './PhotoControl.vue'

const state = store.state
const user = ref('')
const agent = ref('')

function confirm() {
  if (state.form.busy) return
  const missing = { agent: !agent.value.trim(), user: !user.value.trim() }
  if (missing.agent || missing.user) {
    state.form = {
      busy: false,
      agent: missing.agent ? W.names.agentMissing : null,
      user: missing.user ? W.names.userMissing : null,
      whole: null,
      missing,
    }
    void nextTick(() => document.getElementById(missing.agent ? 'name-agent' : 'name-user')?.focus())
    return
  }
  void store.confirmNames(user.value, agent.value)
}

// Typing in a field clears its "empty" sentence.
function typed(field: 'agent' | 'user') {
  if (!state.form.missing[field]) return
  state.form[field] = null
  state.form.missing[field] = false
}
</script>

<template>
  <main data-testid="names-form" class="names">
    <form class="names-form" novalidate @submit.prevent="confirm">
      <div data-testid="names-figure" class="names-figure">
        <AgentPortrait :name="agent" size="names" />
        <PhotoControl :agent="agent.trim()" place="names" :photo="state.names?.photo ?? null" />
      </div>
      <h1 data-testid="names-title" class="names-title">{{ W.names.title }}</h1>
      <p id="names-intro" class="names-intro">{{ W.names.intro }}</p>
      <div class="field">
        <label for="name-agent">{{ W.names.agent }}</label>
        <input
          id="name-agent"
          v-model="agent"
          type="text"
          autocomplete="off"
          autocapitalize="words"
          spellcheck="false"
          maxlength="200"
          required
          :placeholder="W.names.agentExample"
          :aria-invalid="state.form.agent ? 'true' : 'false'"
          :aria-describedby="state.form.agent ? 'name-agent-error' : undefined"
          @input="typed('agent')"
        />
        <p v-if="state.form.agent" id="name-agent-error" class="field-error" role="alert">{{ state.form.agent }}</p>
      </div>
      <div class="field">
        <label for="name-user">{{ W.names.user }}</label>
        <input
          id="name-user"
          v-model="user"
          type="text"
          autocomplete="given-name"
          autocapitalize="words"
          spellcheck="false"
          maxlength="200"
          required
          :placeholder="W.names.userExample"
          :aria-invalid="state.form.user ? 'true' : 'false'"
          :aria-describedby="state.form.user ? 'name-user-error' : undefined"
          @input="typed('user')"
        />
        <p v-if="state.form.user" id="name-user-error" class="field-error" role="alert">{{ state.form.user }}</p>
      </div>
      <p v-if="state.form.whole" class="form-error" role="alert">{{ state.form.whole }}</p>
      <button data-variant="default" class="button primary" type="submit" :disabled="state.form.busy">
        {{ state.form.busy ? W.names.confirming : W.names.confirm }}
      </button>
    </form>
  </main>
</template>
