<script setup lang="ts">
// NamesForm: the first start. The agent's and the user's names are
// confirmed together, under the agent's portrait, whose initial follows
// the agent's name as it is typed. The agent's photo may be chosen here,
// and the round frame then shows it. Under the title: what the names are
// for, and that they are final. Each field starts empty, with an example
// as a dim placeholder, which is never a value. Continue sends only what
// was typed. With a field left empty it sends nothing, says so beside that
// field, and focuses it. A refusal is shown beside the field it is about.
// A field's sentence is its description: a field left empty is said as the
// focus comes to it, and so is no alert, which would say it twice; but
// where the focus is already in that field, as when Enter or the
// keyboard's Go is pressed there, no focus comes, and its sentence is an
// alert. A name the server refuses leaves the focus where it was, and is
// an alert.
//
// As A draws it: the product's name with the App's seal above the form; on
// a phone the form in a column under it, and on a wide screen with a fine
// pointer a card in the middle of the window, the name at its top left. A
// phone on its side keeps the column, and its height.
//
// It has no top, so where the page is drawn beneath a phone's status area
// the ground that every view has there, the kit's ScrollEdge, lies there by
// itself, as deep again as the area: half of it is left at the area's foot,
// as under the top, and behind the clock more. The form begins below it, and
// scrolls beneath it once the keyboard is up.
import { nextTick, ref } from 'vue'
import { Button } from '@/components/ui/button'
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { ScrollEdge } from '@/components/ui/scroll-edge'
import { store } from '../app'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import AppSeal from './AppSeal.vue'
import PhotoControl from './PhotoControl.vue'

const state = store.state
const user = ref('')
const agent = ref('')
// The empty field that already held the focus when Continue found it
// empty, whose sentence is then an alert.
const alerted = ref<'agent' | 'user' | null>(null)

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
    const empty = missing.agent ? 'agent' : 'user'
    alerted.value = document.activeElement?.id === `name-${empty}` ? empty : null
    void nextTick(() => document.getElementById(`name-${empty}`)?.focus())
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
  <div class="relative flex min-h-0 flex-1 flex-col [--status-ground:calc(env(safe-area-inset-top)*2)]">
    <div data-testid="names-ground" class="pointer-events-none absolute inset-x-0 top-0 z-top h-(--status-ground)"><ScrollEdge /></div>
    <main
      data-testid="names-form"
      class="flex flex-1 flex-col items-center gap-6 overflow-y-auto scroll-pt-(--status-ground) pt-[max(var(--status-ground),calc(env(safe-area-inset-top)+--spacing(4)))] pr-[max(--spacing(6),env(safe-area-inset-right))] pb-[calc(env(safe-area-inset-bottom)+--spacing(6))] pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:p-10"
    >
      <p data-testid="names-brand" class="inline-flex items-center gap-2 font-heading text-sm font-semibold md:pointer-fine:fixed md:pointer-fine:top-6 md:pointer-fine:left-8">
        <AppSeal />{{ W.product }}
      </p>
      <form
        class="flex w-full max-w-column-form flex-col gap-5 md:pointer-fine:my-auto md:pointer-fine:rounded-xl md:pointer-fine:border md:pointer-fine:border-border-subtle md:pointer-fine:bg-card md:pointer-fine:p-10 md:pointer-fine:shadow-card"
        novalidate
        @submit.prevent="confirm"
      >
        <div data-testid="names-figure" class="flex flex-col items-center gap-3">
          <AgentPortrait :name="agent" size="names" />
          <PhotoControl :photo="state.names?.photo ?? null">
            <FieldDescription data-testid="names-hint" class="text-center text-xs">{{ W.photo.hint(agent.trim()) }}</FieldDescription>
          </PhotoControl>
        </div>
        <div class="flex flex-col gap-2 text-center">
          <h1 data-testid="names-title" class="font-heading text-2xl font-semibold">{{ W.names.title }}</h1>
          <p id="names-intro" class="text-muted-foreground">{{ W.names.intro }}</p>
        </div>
        <Field>
          <FieldLabel for="name-agent">{{ W.names.agent }}</FieldLabel>
          <Input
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
          <FieldError v-if="state.form.agent" id="name-agent-error" :alert="!state.form.missing.agent || alerted === 'agent'">{{ state.form.agent }}</FieldError>
        </Field>
        <Field>
          <FieldLabel for="name-user">{{ W.names.user }}</FieldLabel>
          <Input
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
          <FieldError v-if="state.form.user" id="name-user-error" :alert="!state.form.missing.user || alerted === 'user'">{{ state.form.user }}</FieldError>
        </Field>
        <FieldError v-if="state.form.whole" data-testid="names-failure">{{ state.form.whole }}</FieldError>
        <Button type="submit" variant="default" size="tall" class="w-full" :disabled="state.form.busy">
          {{ state.form.busy ? W.names.confirming : W.names.confirm }}
        </Button>
      </form>
    </main>
  </div>
</template>
