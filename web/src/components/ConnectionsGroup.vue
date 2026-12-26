<script setup lang="ts">
// ConnectionsGroup: the Connections group in Settings' Agent section,
// under ModelsGroup: the programs and services the agent can use as tools.
// It draws its four parts as a card's groups, each padded and split from
// the next by a hairline, and asks nothing of what holds it but a place in
// the card:
//
// - The user's own servers. Each shows its name, its type, its program's
//   name and argument count or its URL's host, its environment variable
//   names, and "Remove", which asks first. No argument, path or variable
//   value is ever sent to the App, since any of them can hold a key. A
//   server that needs a sign-in says Theophilus cannot provide one, and one
//   that has the name of a service installed with Theophilus that it is not
//   used, and what to do.
// - "Add a connection": a name, then a local program (command, arguments,
//   and environment variables, one NAME=value per line) or a URL. The form
//   explains a refused field before sending, and reports the server's
//   refusals in the same words.
// - "Found in your Claude Code": servers in the user's own Claude Code
//   that are not in the list, each copied whole with one tap.
// - "Account connectors": the switch (the user's own setting) and the
//   account connectors the agent's latest reply had. Each shows its name
//   without Claude Code's leading "claude.ai ", its state and, if it needs
//   its own sign-in, where to sign in, the address on a line of its own.
//   The switch is never disabled while it saves, so it keeps the focus: it
//   is aria-busy and aria-disabled, and a second press is ignored.
//
// Under each connector and server the latest reply reported is what that
// reply found of it (ConnectionSeen). A change takes effect from the
// agent's next message. The group is read each time it is shown, and again
// on a settings notice or when the agent's next run reports its servers;
// the store counts both in `noticed`.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { api } from '../app'
import type { NewConnection, Result } from '../lib/api'
import {
  commandSpaces,
  connectorName,
  nameProblem,
  readEnvironment,
  shapeConnections,
  shapeSeen,
  splitArguments,
  urlProblem,
  type ConnectionsState,
  type OwnServer,
  type Seen,
  type SeenServer,
} from '../lib/connections'
import { clockTime, dayKey, sessionWhen, timeOf } from '../lib/when'
import { W } from '../lib/words'
import { Button } from '@/components/ui/button'
import { CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import ConnectionSeen from './ConnectionSeen.vue'
import ConnectionSummary from './ConnectionSummary.vue'
import SavedLine from './SavedLine'
import Subject from './Subject'
import VisibleText from './VisibleText'

const props = defineProps<{ noticed?: number }>()
const C = W.connections

type Refused = Exclude<Result<unknown>, { ok: true }>
// A field of the add form, by the name its words are sent under.
type FieldName = 'name' | 'command' | 'args' | 'env' | 'url'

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
const errors = ref<Partial<Record<FieldName, string>>>({})
const adding = ref(false)
const FIELDS: readonly FieldName[] = ['name', 'command', 'args', 'env', 'url']
const inputOf = (field: FieldName) => `connection-new-${field}`
const errorOf = (field: FieldName) => `${inputOf(field)}-error`

function described(field: FieldName, says?: string): string | undefined {
  const ids = [says, errors.value[field] ? errorOf(field) : null].filter(Boolean)
  return ids.length ? ids.join(' ') : undefined
}

// What each field of the form carries beside its words: its id, whether it
// is in error and what describes it, no help from the browser with what is
// typed, and the edit that clears its error.
function fieldAttributes(field: FieldName, says?: string) {
  return {
    'id': inputOf(field),
    'autocomplete': 'off',
    'autocapitalize': 'none',
    'spellcheck': 'false',
    'aria-invalid': errors.value[field] ? 'true' : undefined,
    'aria-describedby': described(field, says),
    'onInput': () => edited(field),
  }
}

// The form's contents as the server takes them, or what is wrong with each
// field.
function given(): { server: NewConnection } | { wrong: Partial<Record<FieldName, string>> } {
  const wrong: Partial<Record<FieldName, string>> = {}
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
    errors.value = { [result.field as FieldName]: C[result.error as keyof typeof C] as string }
    focusFirstWrong()
    return
  }
  if (await changed(result)) {
    name.value = command.value = args.value = env.value = url.value = ''
    said.value = C.added
  }
}

// Enter on a segment of the type sends the form, as Enter on a native
// radio did: Reka's radio takes Enter for nothing.
function sendOnEnter(event: KeyboardEvent) {
  (event.target as HTMLButtonElement).form?.requestSubmit()
}

function edited(field: FieldName) {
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

// Which servers' tools are open, by the server's name, kept across reads.
const opened = ref<Record<string, boolean>>({})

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
  <section data-testid="connections-group" class="flex flex-col divide-y divide-border-subtle" aria-labelledby="settings-connections">
    <CardContent data-testid="connections-own">
      <CardHeader>
        <CardTitle id="settings-connections" as="h3" data-testid="settings-sub" tabindex="-1">{{ C.heading }}</CardTitle>
        <CardDescription as="p" data-testid="settings-says">{{ C.says }}</CardDescription>
      </CardHeader>
      <CardDescription v-if="reading && !state" as="p" data-testid="settings-says" role="status">{{ C.reading }}</CardDescription>
      <FieldError v-if="sentence">{{ sentence }}</FieldError>
      <template v-if="state">
        <ItemGroup v-if="servers.length" data-testid="connections-list">
          <Item v-for="(server, index) in servers" :key="server.name" data-testid="connection">
            <ItemContent>
              <ConnectionSummary :server="server" :control="`connection-${index}`" />
              <ItemDescription v-if="server.env.length" data-testid="connection-names">{{ C.environment }}<template v-for="(each, at) in server.env" :key="each">{{ at ? ', ' : '' }}<Subject :text="each" /></template></ItemDescription>
              <ItemDescription v-if="server.leftOut === 'named_like_a_module'" data-testid="connection-not-used">{{ C.notUsed }}</ItemDescription>
              <ConnectionSeen v-if="seenOwn(server)" v-model:open="opened[`own-${server.name}`]" :server="seenOwn(server)!" :control="`connection-${index}`">
                <ItemDescription v-if="seenOwn(server)!.status === 'needs-auth'" data-testid="connection-own-sign-in">{{ C.ownSignIn }}</ItemDescription>
              </ConnectionSeen>
            </ItemContent>
            <ItemActions>
              <Button
                :id="`connection-${index}-remove`"
                variant="outline"
                type="button"
                :disabled="removing !== null"
                :aria-expanded="asking === server.name ? 'true' : 'false'"
                :aria-describedby="`connection-${index}-name`"
                @click="asking === server.name ? cancelRemove(index) : askRemove(server, index)"
              >
                {{ removing === server.name ? C.removing : C.remove }}
              </Button>
            </ItemActions>
            <!-- The question before a removal, on a line of its own under
                 the row, on the sunken fill of the request's well. -->
            <div v-if="asking === server.name" data-testid="connection-ask" class="flex basis-full flex-col gap-2 rounded-md border border-border-subtle bg-sunken p-3" role="group" :aria-labelledby="`connection-${index}-ask`">
              <p :id="`connection-${index}-ask`" data-testid="connection-ask-words" class="font-semibold wrap-anywhere">{{ C.removeAsk[0] }}<VisibleText :text="server.name" ascii />{{ C.removeAsk[1] }}</p>
              <CardDescription as="p" data-testid="settings-says">{{ C.removeSays }}</CardDescription>
              <div class="flex flex-wrap gap-2">
                <Button :id="`connection-${index}-confirm`" type="button" :disabled="removing !== null" @click="remove(server)">
                  {{ removing === server.name ? C.removing : C.remove }}
                </Button>
                <Button variant="outline" type="button" :disabled="removing !== null" @click="cancelRemove(index)">{{ C.cancel }}</Button>
              </div>
            </div>
          </Item>
        </ItemGroup>
        <CardDescription v-else as="p" data-testid="connections-none">{{ C.none }}</CardDescription>
        <FieldError v-if="changeSentence">{{ changeSentence }}</FieldError>
        <SavedLine data-testid="connections-said" :says="said" />
      </template>
    </CardContent>

    <CardContent v-if="state">
      <form data-testid="connection-add-form" class="flex flex-col gap-4" novalidate aria-labelledby="connection-add-heading" @submit.prevent="add">
        <CardTitle id="connection-add-heading" as="h4" data-testid="settings-subheading">{{ C.add }}</CardTitle>
        <Field>
          <FieldLabel :for="inputOf('name')">{{ C.name }}</FieldLabel>
          <Input v-model="name" v-bind="fieldAttributes('name')" type="text" :placeholder="C.namePlaceholder" />
          <FieldError v-if="errors.name" :id="errorOf('name')" :alert="false">{{ errors.name }}</FieldError>
        </Field>
        <!-- The type is named once, by its radio group: its label is drawn
             as a field's, and no fieldset round it names it again. -->
        <div class="flex flex-col items-start gap-1.5">
          <FieldLabel id="connection-type-label" as="span">{{ C.type }}</FieldLabel>
          <RadioGroup v-model="kind" aria-labelledby="connection-type-label" @keydown.enter="sendOnEnter">
            <RadioGroupItem id="connection-new-program" value="program">{{ C.program }}</RadioGroupItem>
            <RadioGroupItem id="connection-new-kind-url" value="url">{{ C.url }}</RadioGroupItem>
          </RadioGroup>
        </div>
        <template v-if="kind === 'program'">
          <Field>
            <FieldLabel :for="inputOf('command')">{{ C.command }}</FieldLabel>
            <Input v-model="command" v-bind="fieldAttributes('command')" type="text" class="font-mono" :placeholder="C.commandPlaceholder" />
            <FieldError v-if="errors.command" :id="errorOf('command')" :alert="false">{{ errors.command }}</FieldError>
          </Field>
          <Field>
            <FieldLabel :for="inputOf('args')">{{ C.arguments }}</FieldLabel>
            <Input v-model="args" v-bind="fieldAttributes('args', 'connection-new-args-says')" type="text" class="font-mono" :placeholder="C.argumentsPlaceholder" />
            <FieldDescription id="connection-new-args-says" data-testid="settings-says">{{ C.argumentsSays }}</FieldDescription>
            <FieldError v-if="errors.args" :id="errorOf('args')" :alert="false">{{ errors.args }}</FieldError>
          </Field>
          <Field>
            <FieldLabel :for="inputOf('env')">{{ C.variables }}</FieldLabel>
            <Textarea v-model="env" v-bind="fieldAttributes('env', 'connection-new-env-says')" class="font-mono" rows="2" />
            <FieldDescription id="connection-new-env-says" data-testid="settings-says">{{ C.variablesSays }}</FieldDescription>
            <FieldError v-if="errors.env" :id="errorOf('env')" :alert="false">{{ errors.env }}</FieldError>
          </Field>
        </template>
        <Field v-else>
          <FieldLabel :for="inputOf('url')">{{ C.address }}</FieldLabel>
          <Input v-model="url" v-bind="fieldAttributes('url')" type="url" inputmode="url" class="font-mono" :placeholder="C.addressPlaceholder" />
          <FieldError v-if="errors.url" :id="errorOf('url')" :alert="false">{{ errors.url }}</FieldError>
        </Field>
        <CardDescription as="p" data-testid="settings-says">{{ C.nextMessage }}</CardDescription>
        <div class="flex flex-wrap gap-2">
          <Button id="connection-add" type="submit" class="max-w-full whitespace-normal" :disabled="adding">{{ adding ? C.adding : C.addButton }}</Button>
        </div>
      </form>
    </CardContent>

    <CardContent v-if="state && found.length">
      <section data-testid="connections-found" class="flex flex-col gap-4" aria-labelledby="connections-found-heading">
        <CardHeader>
          <CardTitle id="connections-found-heading" as="h4" data-testid="settings-subheading">{{ C.foundHeading }}</CardTitle>
          <CardDescription as="p" data-testid="settings-says">{{ C.foundSays }}</CardDescription>
        </CardHeader>
        <ItemGroup data-testid="connections-list">
          <Item v-for="(server, index) in found" :key="server.name" data-testid="connection">
            <ItemContent>
              <ConnectionSummary :server="server" :control="`connection-found-${index}`" />
            </ItemContent>
            <ItemActions>
              <Button
                :id="`connection-found-${index}`"
                variant="outline"
                type="button"
                :disabled="copying !== null"
                :aria-describedby="`connection-found-${index}-name`"
                @click="copy(server.name)"
              >
                {{ copying === server.name ? C.adding : C.addFound }}
              </Button>
            </ItemActions>
          </Item>
        </ItemGroup>
      </section>
    </CardContent>

    <CardContent v-if="state" data-testid="connections-account">
      <Switch
        id="account-connectors"
        :model-value="on"
        aria-describedby="account-connectors-says account-connectors-slow account-connectors-change"
        :aria-disabled="switching ? 'true' : undefined"
        :aria-busy="switching ? 'true' : undefined"
        @update:model-value="toggle"
      >
        <span data-testid="switch-label">{{ C.account }}</span>
        <template #state><span data-testid="switch-state">{{ on ? W.settings.on : W.settings.off }}</span></template>
      </Switch>
      <div class="flex flex-col gap-1">
        <CardDescription as="p" id="account-connectors-says" data-testid="settings-says">{{ C.accountSays }}</CardDescription>
        <CardDescription as="p" id="account-connectors-slow" data-testid="settings-says">{{ C.accountSlow }}</CardDescription>
        <CardDescription as="p" id="account-connectors-change" data-testid="settings-says">{{ C.accountChange }}</CardDescription>
        <CardDescription v-if="!on" as="p" data-testid="connections-account-line">{{ C.accountOff }}</CardDescription>
        <CardDescription v-else-if="accountSeen === null" as="p" data-testid="connections-account-line">{{ C.accountBefore }}</CardDescription>
        <template v-else>
          <CardDescription as="p" data-testid="connections-account-line">{{ seenWhen }}</CardDescription>
          <CardDescription v-if="!accountSeen.length" as="p" data-testid="settings-says">{{ C.accountNone }}</CardDescription>
        </template>
      </div>
      <ItemGroup v-if="on && accountSeen?.length" data-testid="connections-account-list">
        <Item v-for="(connector, index) in accountSeen" :key="connector.name" data-testid="connection">
          <ItemContent>
            <ItemTitle :id="`connector-${index}-name`" data-testid="connection-name"><VisibleText :text="connectorName(connector.name)" ascii /></ItemTitle>
            <ConnectionSeen v-model:open="opened[`account-${connector.name}`]" :server="connector" :control="`connector-${index}`">
              <ItemDescription v-if="connector.status === 'needs-auth'" data-testid="settings-says">{{ C.signIn }}<br /><a :href="C.signInAddress" target="_blank" rel="noopener noreferrer">{{ C.signInLink }}</a></ItemDescription>
            </ConnectionSeen>
          </ItemContent>
        </Item>
      </ItemGroup>
    </CardContent>
  </section>
</template>
