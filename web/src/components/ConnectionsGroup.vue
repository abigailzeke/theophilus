<script setup lang="ts">
// ConnectionsGroup: the Connections group in Settings' Agent section,
// under ModelsGroup: the programs and services the agent can use as tools.
//
// - The user's own servers. Each shows its name, its type, its program's
//   name and argument count or its URL's host, its environment variable
//   names, and "Remove", which asks first. No argument, path or variable
//   value is ever sent to the App, since any of them can hold a key. A
//   server that needs a sign-in says Theophilus cannot provide one.
// - "Add a connection": a name, then a local program (command, arguments,
//   and environment variables, one NAME=value per line) or a URL. The form
//   explains a refused field before sending, and reports the server's
//   refusals in the same words.
// - "Found in your Claude Code": servers in the user's own Claude Code
//   that are not in the list, each copied whole with one tap.
// - "Account connectors": the switch (the user's own setting) and the
//   account connectors the agent's latest reply had. Each shows its state
//   and, if it needs its own sign-in, where to sign in. The switch is never
//   disabled while it saves, so it keeps the focus: it is aria-busy and
//   aria-disabled, and a second press is ignored.
//
// Under each connector and server the latest reply reported is its tool
// count, which opens to the tool names as the server gives them. Claude
// Code gives no tool descriptions, so none are shown. A change takes
// effect from the agent's next message. The group is read each time it is
// shown, and again on a settings notice or when the agent's next run
// reports its servers; the store counts both in `noticed`.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { api } from '../app'
import type { NewConnection, Result } from '../lib/api'
import {
  commandSpaces,
  nameProblem,
  readEnvironment,
  shapeConnections,
  shapeSeen,
  splitArguments,
  urlProblem,
  type ConnectionsState,
  type FoundServer,
  type OwnServer,
  type Seen,
  type SeenServer,
} from '../lib/connections'
import { clockTime, dayKey, sessionWhen, timeOf } from '../lib/when'
import { W } from '../lib/words'
import VisibleText from './VisibleText'

const props = defineProps<{ noticed?: number }>()
const C = W.connections

type Refused = Exclude<Result<unknown>, { ok: true }>
type Field = 'name' | 'command' | 'args' | 'env' | 'url'

const state = ref<ConnectionsState | null>(null)
const seen = ref<Seen | null>(null)
const reading = ref(true)
const sentence = ref<string | null>(null)
const changeSentence = ref<string | null>(null)
const said = ref<string | null>(null)

function readFailure(result: Refused): string {
  if (result.kind === 'unreachable') return C.readUnreachable
  if (result.error === 'settings_unreadable') return C.readUnreadable
  return C.readFailed
}

function changeFailure(result: Refused): string {
  if (result.kind === 'unreachable') return C.saveUnreachable
  if (result.error === 'settings_unreadable') return C.saveUnreadable
  if (result.error === 'not_offered') return C.not_offered
  if (result.error === 'unknown_connection') return C.unknown_connection
  return C.saveFailed
}

// Shapes a server answer into the connections state. Returns whether it
// could.
function take(result: Result<unknown>): boolean {
  if (!result.ok) return false
  const shaped = shapeConnections(result.data)
  if (!shaped) return false
  state.value = shaped
  return true
}

async function read(): Promise<void> {
  reading.value = true
  const result = await api.connections()
  reading.value = false
  if (!take(result)) {
    sentence.value = result.ok ? C.readFailed : readFailure(result)
    return
  }
  sentence.value = null
}

async function readSeen(): Promise<void> {
  const result = await api.mcpServers()
  if (result.ok) seen.value = shapeSeen(result.data)
}

// After a change whose answer was lost or refused, reads the connections
// again and shows what the server holds.
async function changed(result: Result<unknown>): Promise<boolean> {
  if (take(result)) return true
  changeSentence.value = result.ok ? C.saveFailed : changeFailure(result)
  await read()
  return false
}

const servers = computed(() => state.value?.servers ?? [])
// What follows a server's type: its program's name and argument count, or
// its URL's host. Null when there is neither.
const thing = (server: OwnServer | FoundServer): { code: string; after: string } | null => {
  if (server.kind === 'program' && server.command !== null) return { code: server.command, after: server.arguments ? C.argumentCount(server.arguments) : '' }
  if (server.kind === 'url' && server.host !== null) return { code: server.host, after: '' }
  return null
}
const kindWord = (kind: OwnServer['kind']) => (kind === 'program' ? C.program : kind === 'url' ? C.url : C.unknownKind)

const asking = ref<string | null>(null)
const removing = ref<string | null>(null)

function askRemove(server: OwnServer, index: number) {
  asking.value = server.name
  said.value = null
  void nextTick(() => document.getElementById(`connection-${index}-confirm`)?.focus())
}

function cancelRemove(index: number) {
  asking.value = null
  void nextTick(() => document.getElementById(`connection-${index}-remove`)?.focus())
}

async function remove(server: OwnServer) {
  if (removing.value !== null) return
  removing.value = server.name
  changeSentence.value = null
  const result = await api.removeConnection(server.name)
  removing.value = null
  asking.value = null
  if (await changed(result)) {
    said.value = C.removed
    void nextTick(() => document.getElementById('settings-connections')?.focus())
  }
}

// The add form.
const name = ref('')
const kind = ref<'program' | 'url'>('program')
const command = ref('')
const args = ref('')
const env = ref('')
const url = ref('')
const errors = ref<Partial<Record<Field, string>>>({})
const adding = ref(false)
const FIELDS: readonly Field[] = ['name', 'command', 'args', 'env', 'url']
const inputOf = (field: Field) => `connection-new-${field}`

function described(field: Field, says?: string): string | undefined {
  const ids = [says, errors.value[field] ? `${inputOf(field)}-error` : null].filter(Boolean)
  return ids.length ? ids.join(' ') : undefined
}

// The form's contents as the server takes them, or what is wrong with each
// field.
function given(): { server: NewConnection } | { wrong: Partial<Record<Field, string>> } {
  const wrong: Partial<Record<Field, string>> = {}
  const problem = nameProblem(name.value, servers.value.map((server) => server.name))
  if (problem) wrong.name = C[problem]
  if (kind.value === 'url') {
    if (urlProblem(url.value.trim())) wrong.url = C.url_form
    if (Object.keys(wrong).length) return { wrong }
    return { server: { name: name.value, url: url.value.trim() } }
  }
  if (!command.value.trim()) wrong.command = C.command_missing
  else if (/[\x00-\x1f\x7f]/.test(command.value)) wrong.command = C.command_form
  else if (commandSpaces(command.value)) wrong.command = C.command_spaces
  const split = splitArguments(args.value)
  if (split === null) wrong.args = C.argsQuote
  const read = readEnvironment(env.value)
  if ('line' in read) wrong.env = C.envLine(read.line)
  if (Object.keys(wrong).length || split === null || 'line' in read) return { wrong }
  return { server: { name: name.value, command: command.value.trim(), args: split, env: read.env } }
}

function focusFirstWrong() {
  const first = FIELDS.find((field) => errors.value[field])
  if (first) void nextTick(() => document.getElementById(inputOf(first))?.focus())
}

async function add() {
  if (adding.value) return
  said.value = null
  changeSentence.value = null
  const form = given()
  if ('wrong' in form) {
    errors.value = form.wrong
    focusFirstWrong()
    return
  }
  errors.value = {}
  adding.value = true
  const result = await api.addConnection(form.server)
  adding.value = false
  if (!result.ok && result.kind === 'refused' && result.field && Object.hasOwn(C, result.error) && (FIELDS as readonly string[]).includes(result.field)) {
    errors.value = { [result.field as Field]: C[result.error as keyof typeof C] as string }
    focusFirstWrong()
    return
  }
  if (await changed(result)) {
    name.value = command.value = args.value = env.value = url.value = ''
    said.value = C.added
  }
}

function edited(field: Field) {
  if (errors.value[field]) errors.value = { ...errors.value, [field]: undefined }
}

// Servers found in the user's own Claude Code.
const found = computed(() => state.value?.found ?? [])
const copying = ref<string | null>(null)
async function copy(server: string) {
  if (copying.value !== null) return
  copying.value = server
  said.value = null
  changeSentence.value = null
  const result = await api.copyConnection(server)
  copying.value = null
  if (await changed(result)) said.value = C.added
}

// The account's connectors.
const on = computed(() => state.value?.connectors.on ?? false)
const switching = ref(false)
async function toggle() {
  if (switching.value || !state.value) return
  switching.value = true
  said.value = null
  changeSentence.value = null
  const result = await api.accountConnectors(!on.value)
  switching.value = false
  await changed(result)
}

// What the agent's latest reply found: the account's connectors, once a
// run with them on has reported them, and each of the user's own servers.
const accountSeen = computed(() => (seen.value && seen.value.connectors === true && seen.value.seenAt ? seen.value.servers.filter((server) => server.from === 'account') : null))
const seenWhen = computed(() => {
  const at = timeOf(seen.value?.seenAt)
  if (!at) return null
  const today = dayKey(at) === dayKey(new Date())
  return C.seenAt(today ? C.seenToday(clockTime(at, undefined, false)) : C.seenOn(sessionWhen(at.toISOString())))
})
const seenOwn = (server: OwnServer): SeenServer | null => seen.value?.servers.find((each) => each.from === 'server_list' && each.name === server.name) ?? null

const STATES: Record<string, string> = {
  connected: C.connected,
  pending: C.pending,
  failed: C.failed,
  'needs-auth': C.needsAuth,
  disabled: C.disabled,
}
const stateWord = (status: string | null) => (status === null ? null : Object.hasOwn(STATES, status) ? STATES[status] : status)

const opened = ref<Record<string, boolean>>({})
const toggleTools = (key: string) => (opened.value = { ...opened.value, [key]: !opened.value[key] })

onMounted(() => {
  void read()
  void readSeen()
})
// On a settings notice from any device, or when the agent's latest run
// reports its servers, reads both again. The connections are not read
// while this device's own change is in flight.
watch(
  () => props.noticed,
  () => {
    void readSeen()
    if (!adding.value && removing.value === null && copying.value === null && !switching.value) void read()
  },
)
</script>

<template>
  <section data-testid="connections-group" class="settings-group connections" aria-labelledby="settings-connections">
    <h3 id="settings-connections" data-testid="settings-sub" class="settings-sub" tabindex="-1">{{ C.heading }}</h3>
    <p data-testid="settings-says" class="settings-says">{{ C.says }}</p>
    <p v-if="reading && !state" data-testid="settings-says" class="settings-says" role="status">{{ C.reading }}</p>
    <p v-if="sentence" class="form-error" role="alert">{{ sentence }}</p>

    <template v-if="state">
      <ul v-if="servers.length" data-testid="connections-list" class="connections-list">
        <li v-for="(server, index) in servers" :key="server.name" data-testid="connection" class="connection">
          <div class="connection-row">
            <div class="connection-text">
              <p :id="`connection-${index}-name`" data-testid="connection-name" class="connection-name"><VisibleText :text="server.name" ascii /></p>
              <p data-testid="connection-thing" class="connection-thing">
                {{ kindWord(server.kind)
                }}<template v-if="thing(server)"
                  >{{ C.between }}<code class="subject"><VisibleText :text="thing(server)!.code" ascii /></code>{{ thing(server)!.after }}</template
                >
              </p>
              <p v-if="server.env.length" data-testid="connection-names" class="connection-names">
                {{ C.environment
                }}<template v-for="(each, at) in server.env" :key="each"
                  >{{ at ? ', ' : '' }}<code class="subject"><VisibleText :text="each" ascii /></code></template
                >
              </p>
              <template v-if="seenOwn(server)">
                <p data-testid="connection-state" class="connection-state" :class="{ 'connection-state-warn': seenOwn(server)!.status === 'needs-auth' || seenOwn(server)!.status === 'failed' }">
                  {{ stateWord(seenOwn(server)!.status) }}
                </p>
                <p v-if="seenOwn(server)!.status === 'needs-auth'" data-testid="connection-own-sign-in" class="settings-says connection-own-sign-in">{{ C.ownSignIn }}</p>
                <template v-if="seenOwn(server)!.tools?.length">
                  <button
                    :id="`connection-${index}-tools-toggle`"
                    data-variant="ghost" class="button quiet connection-tools-toggle"
                    type="button"
                    :aria-expanded="opened[`own-${server.name}`] ? 'true' : 'false'"
                    :aria-controls="`connection-${index}-tools`"
                    :aria-describedby="`connection-${index}-name`"
                    @click="toggleTools(`own-${server.name}`)"
                  >
                    {{ C.tools(seenOwn(server)!.tools!.length) }}
                  </button>
                  <ul v-show="opened[`own-${server.name}`]" :id="`connection-${index}-tools`" class="connection-tools">
                    <li v-for="tool in seenOwn(server)!.tools" :key="tool"><code class="subject"><VisibleText :text="tool" ascii /></code></li>
                  </ul>
                </template>
                <p v-else-if="seenOwn(server)!.status === 'connected'" data-testid="settings-says" class="settings-says">{{ C.noTools }}</p>
              </template>
            </div>
            <button
              :id="`connection-${index}-remove`"
              data-variant="outline" class="button"
              type="button"
              :disabled="removing !== null"
              :aria-expanded="asking === server.name ? 'true' : 'false'"
              :aria-describedby="`connection-${index}-name`"
              @click="asking === server.name ? cancelRemove(index) : askRemove(server, index)"
            >
              {{ removing === server.name ? C.removing : C.remove }}
            </button>
          </div>
          <div v-if="asking === server.name" data-testid="connection-ask" class="connection-ask" role="group" :aria-labelledby="`connection-${index}-ask`">
            <p :id="`connection-${index}-ask`" data-testid="connection-ask-words" class="connection-ask-words">
              {{ C.removeAsk[0] }}<VisibleText :text="server.name" ascii />{{ C.removeAsk[1] }}
            </p>
            <p data-testid="settings-says" class="settings-says">{{ C.removeSays }}</p>
            <div class="row-actions">
              <button :id="`connection-${index}-confirm`" data-variant="default" class="button primary" type="button" :disabled="removing !== null" @click="remove(server)">
                {{ removing === server.name ? C.removing : C.remove }}
              </button>
              <button data-variant="outline" class="button" type="button" :disabled="removing !== null" @click="cancelRemove(index)">{{ C.cancel }}</button>
            </div>
          </div>
        </li>
      </ul>
      <p v-else data-testid="connections-none" class="settings-says connections-none">{{ C.none }}</p>
      <p v-if="changeSentence" class="form-error" role="alert">{{ changeSentence }}</p>
      <p data-testid="connections-said" class="connections-said settings-says" role="status">{{ said ?? '' }}</p>

      <form data-testid="connection-add-form" class="connection-add" novalidate aria-labelledby="connection-add-heading" @submit.prevent="add">
        <h4 id="connection-add-heading" data-testid="settings-subheading" class="settings-subheading">{{ C.add }}</h4>
        <div class="field">
          <label :for="inputOf('name')">{{ C.name }}</label>
          <input
            :id="inputOf('name')"
            v-model="name"
            type="text"
            autocomplete="off"
            autocapitalize="none"
            spellcheck="false"
            :placeholder="C.namePlaceholder"
            :aria-invalid="errors.name ? 'true' : undefined"
            :aria-describedby="described('name')"
            @input="edited('name')"
          />
          <p v-if="errors.name" :id="`${inputOf('name')}-error`" class="field-error">{{ errors.name }}</p>
        </div>
        <fieldset class="field connection-type">
          <legend>{{ C.type }}</legend>
          <div class="connection-kinds">
            <label class="connection-kind-choice" :class="{ chosen: kind === 'program' }">
              <input id="connection-new-program" v-model="kind" type="radio" name="connection-kind" value="program" />
              <span>{{ C.program }}</span>
            </label>
            <label class="connection-kind-choice" :class="{ chosen: kind === 'url' }">
              <input id="connection-new-kind-url" v-model="kind" type="radio" name="connection-kind" value="url" />
              <span>{{ C.url }}</span>
            </label>
          </div>
        </fieldset>
        <template v-if="kind === 'program'">
          <div class="field">
            <label :for="inputOf('command')">{{ C.command }}</label>
            <input
              :id="inputOf('command')"
              v-model="command"
              class="mono"
              type="text"
              autocomplete="off"
              autocapitalize="none"
              spellcheck="false"
              :placeholder="C.commandPlaceholder"
              :aria-invalid="errors.command ? 'true' : undefined"
              :aria-describedby="described('command')"
              @input="edited('command')"
            />
            <p v-if="errors.command" :id="`${inputOf('command')}-error`" class="field-error">{{ errors.command }}</p>
          </div>
          <div class="field">
            <label :for="inputOf('args')">{{ C.arguments }}</label>
            <input
              :id="inputOf('args')"
              v-model="args"
              class="mono"
              type="text"
              autocomplete="off"
              autocapitalize="none"
              spellcheck="false"
              :placeholder="C.argumentsPlaceholder"
              :aria-invalid="errors.args ? 'true' : undefined"
              :aria-describedby="described('args', 'connection-new-args-says')"
              @input="edited('args')"
            />
            <p id="connection-new-args-says" data-testid="settings-says" class="settings-says">{{ C.argumentsSays }}</p>
            <p v-if="errors.args" :id="`${inputOf('args')}-error`" class="field-error">{{ errors.args }}</p>
          </div>
          <div class="field">
            <label :for="inputOf('env')">{{ C.variables }}</label>
            <textarea
              :id="inputOf('env')"
              v-model="env"
              class="mono"
              rows="2"
              autocomplete="off"
              autocapitalize="none"
              spellcheck="false"
              :aria-invalid="errors.env ? 'true' : undefined"
              :aria-describedby="described('env', 'connection-new-env-says')"
              @input="edited('env')"
            ></textarea>
            <p id="connection-new-env-says" data-testid="settings-says" class="settings-says">{{ C.variablesSays }}</p>
            <p v-if="errors.env" :id="`${inputOf('env')}-error`" class="field-error">{{ errors.env }}</p>
          </div>
        </template>
        <div v-else class="field">
          <label :for="inputOf('url')">{{ C.address }}</label>
          <input
            :id="inputOf('url')"
            v-model="url"
            class="mono"
            type="url"
            inputmode="url"
            autocomplete="off"
            autocapitalize="none"
            spellcheck="false"
            :placeholder="C.addressPlaceholder"
            :aria-invalid="errors.url ? 'true' : undefined"
            :aria-describedby="described('url')"
            @input="edited('url')"
          />
          <p v-if="errors.url" :id="`${inputOf('url')}-error`" class="field-error">{{ errors.url }}</p>
        </div>
        <p data-testid="settings-says" class="settings-says">{{ C.nextMessage }}</p>
        <div class="row-actions">
          <button id="connection-add" data-variant="default" class="button primary" type="submit" :disabled="adding">{{ adding ? C.adding : C.addButton }}</button>
        </div>
      </form>

      <section v-if="found.length" data-testid="connections-found" class="connections-found" aria-labelledby="connections-found-heading">
        <h4 id="connections-found-heading" data-testid="settings-subheading" class="settings-subheading">{{ C.foundHeading }}</h4>
        <p data-testid="settings-says" class="settings-says">{{ C.foundSays }}</p>
        <ul data-testid="connections-list" class="connections-list">
          <li v-for="(server, index) in found" :key="server.name" data-testid="connection" class="connection">
            <div class="connection-row">
              <div class="connection-text">
                <p :id="`connection-found-${index}-name`" data-testid="connection-name" class="connection-name"><VisibleText :text="server.name" ascii /></p>
                <p data-testid="connection-thing" class="connection-thing">
                  {{ kindWord(server.kind)
                  }}<template v-if="thing(server)"
                    >{{ C.between }}<code class="subject"><VisibleText :text="thing(server)!.code" ascii /></code>{{ thing(server)!.after }}</template
                  >
                </p>
              </div>
              <button
                :id="`connection-found-${index}`"
                data-variant="outline" class="button"
                type="button"
                :disabled="copying !== null"
                :aria-describedby="`connection-found-${index}-name`"
                @click="copy(server.name)"
              >
                {{ copying === server.name ? C.adding : C.addFound }}
              </button>
            </div>
          </li>
        </ul>
      </section>

      <div data-testid="connections-account" class="connections-account">
        <button
          id="account-connectors"
          class="switch switch-calm"
          type="button"
          role="switch"
          :aria-checked="on ? 'true' : 'false'"
          aria-describedby="account-connectors-says account-connectors-slow account-connectors-change"
          :aria-disabled="switching ? 'true' : undefined"
          :aria-busy="switching ? 'true' : undefined"
          @click="toggle"
        >
          <span data-testid="switch-label" class="switch-label">{{ C.account }}</span>
          <span data-testid="switch-state" class="switch-state">{{ on ? W.settings.on : W.settings.off }}</span>
          <span data-testid="switch-track" class="switch-track" aria-hidden="true"><span class="switch-thumb"></span></span>
        </button>
        <p id="account-connectors-says" data-testid="settings-says" class="settings-says">{{ C.accountSays }}</p>
        <p id="account-connectors-slow" data-testid="settings-says" class="settings-says">{{ C.accountSlow }}</p>
        <p id="account-connectors-change" data-testid="settings-says" class="settings-says">{{ C.accountChange }}</p>
        <p v-if="!on" data-testid="connections-account-line" class="settings-says connections-account-line">{{ C.accountOff }}</p>
        <p v-else-if="accountSeen === null" data-testid="connections-account-line" class="settings-says connections-account-line">{{ C.accountBefore }}</p>
        <template v-else>
          <p data-testid="connections-account-line" class="settings-says connections-account-line">{{ seenWhen }}</p>
          <p v-if="!accountSeen.length" data-testid="settings-says" class="settings-says">{{ C.accountNone }}</p>
          <ul v-else data-testid="connections-account-list" class="connections-list connections-account-list">
            <li v-for="(connector, index) in accountSeen" :key="connector.name" data-testid="connection" class="connection">
              <div class="connection-text">
                <p :id="`connector-${index}-name`" data-testid="connection-name" class="connection-name"><VisibleText :text="connector.name" ascii /></p>
                <p data-testid="connection-state" class="connection-state" :class="{ 'connection-state-warn': connector.status === 'needs-auth' || connector.status === 'failed' }">
                  {{ stateWord(connector.status) }}
                </p>
                <p v-if="connector.status === 'needs-auth'" data-testid="settings-says" class="settings-says">
                  {{ C.signIn[0] }}<a :href="C.signInAddress" target="_blank" rel="noopener noreferrer">{{ C.signIn[1] }}</a>{{ C.signIn[2] }}
                </p>
                <template v-if="connector.tools?.length">
                  <button
                    :id="`connector-${index}-tools-toggle`"
                    data-variant="ghost" class="button quiet connection-tools-toggle"
                    type="button"
                    :aria-expanded="opened[`account-${connector.name}`] ? 'true' : 'false'"
                    :aria-controls="`connector-${index}-tools`"
                    :aria-describedby="`connector-${index}-name`"
                    @click="toggleTools(`account-${connector.name}`)"
                  >
                    {{ C.tools(connector.tools.length) }}
                  </button>
                  <ul v-show="opened[`account-${connector.name}`]" :id="`connector-${index}-tools`" class="connection-tools">
                    <li v-for="tool in connector.tools" :key="tool"><code class="subject"><VisibleText :text="tool" ascii /></code></li>
                  </ul>
                </template>
                <p v-else-if="connector.status === 'connected'" data-testid="settings-says" class="settings-says">{{ C.noTools }}</p>
              </div>
            </li>
          </ul>
        </template>
      </div>
    </template>
  </section>
</template>
