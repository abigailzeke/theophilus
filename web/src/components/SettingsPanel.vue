<script setup lang="ts">
// SettingsPanel: the Settings screen, in four sections, each a
// CollapsibleSection of the kit, its heading and the line describing it
// always shown and the rest opened by a press; all closed as Settings is
// opened:
// - Agent: the agent's portrait and name, then PauseSwitch, ModelsGroup
//   and ConnectionsGroup;
// - Session: the open session's context usage, and the week's usage of the
//   account, where the provider reports it, which its line then names;
// - You: the user's name, this device's appearance, and the permissions.
//   Each saved permission is described in the words "Always allow" used,
//   with a control that removes it. The "Allow all shell commands" switch
//   has its warning always beside it, and under that, when a change takes
//   effect;
// - Log: the control that opens the log.
// The component does not depend on where it is shown.
//
// As A draws it: a page padded within the column, its sides clear of the
// safe areas; each section a card, its heading and its line over its
// groups, split by hairlines; the context and, where the provider reports
// it, the week's usage, empty while there is no reading, as bars;
// Appearance as segments; and the shell switch as a row, its warning a red
// band under it.
import { TriangleAlertIcon } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { CollapsibleSection } from '@/components/ui/collapsible'
import { FieldError } from '@/components/ui/field'
import { Item, ItemActions, ItemGroup, ItemText } from '@/components/ui/item'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Switch } from '@/components/ui/switch'
import { api, store } from '../app'
import type { Grant, Names } from '../lib/api'
import { APPEARANCES, appearanceKept, appliedAppearance, chooseAppearance, followAppearance, type Appearance } from '../lib/appearance'
import { useNow } from '../lib/clock'
import { contextHalf, contextReading, type ContextNumbers } from '../lib/context'
import { grantWords } from '../lib/grants'
import { refusalWords, type Refused } from '../lib/settings-refusal'
import { usageReading } from '../lib/usage'
import { W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import ConnectionsGroup from './ConnectionsGroup.vue'
import MeterBar from './MeterBar.vue'
import ModelsGroup from './ModelsGroup.vue'
import PauseSwitch from './PauseSwitch.vue'
import WordsText from './WordsText'

const props = defineProps<{
  names: Names | null
  noticed?: number
  context?: ContextNumbers | null
  // Whether it is shown on the way back from the log.
  backFromLog?: boolean
}>()
const emit = defineEmits<{ openLog: [] }>()

const grants = ref<Grant[]>([])
const everyShell = ref(false)
const loaded = ref(false)
const reading = ref(true)
const sentence = ref<string | null>(null)
const removing = ref<Record<string, boolean>>({})
// While the shell setting saves, its switch is aria-busy and aria-disabled
// and ignores presses. It is never disabled, which would lose the keyboard
// focus.
const switching = ref(false)

// Reads the grants and the shell setting from the server, and shows them.
// Returns whether the read succeeded.
async function read(): Promise<boolean> {
  reading.value = true
  const result = await api.grants()
  reading.value = false
  if (!result.ok) {
    sentence.value = refusalWords(result)
    return false
  }
  grants.value = result.data.grants
  everyShell.value = result.data.every_shell_command
  loaded.value = true
  return true
}

// After a change or removal whose answer was lost or refused, reads the
// settings again and shows what the server holds. The server may have
// applied the change before the answer was lost.
async function readAgain(result: Refused) {
  const said = refusalWords(result)
  if (await read()) sentence.value = result.kind === 'unreachable' ? W.settings.reread : said
}

async function remove(grant: Grant) {
  const id = grant.id
  if (!id || removing.value[id]) return
  removing.value = { ...removing.value, [id]: true }
  sentence.value = null
  const result = await api.removeGrant(id)
  removing.value = { ...removing.value, [id]: false }
  if (result.ok) await read()
  else await readAgain(result)
}

async function toggle() {
  if (switching.value || !loaded.value) return
  switching.value = true
  sentence.value = null
  const result = await api.everyShellCommand(!everyShell.value)
  switching.value = false
  if (result.ok) everyShell.value = result.data.every_shell_command
  else await readAgain(result)
}

// The appearance as the page shows it. A choice applies at once, and one
// made in another tab is shown too. If the browser could not store a
// choice, a line under it says so until a choice is stored.
const appearance = ref<Appearance>(appliedAppearance())
const unkept = ref(!appearanceKept())
const APPEARANCE_WORDS: Record<Appearance, string> = {
  system: W.settings.appearanceSystem,
  light: W.settings.appearanceLight,
  dark: W.settings.appearanceDark,
}
function choose(choice: Appearance) {
  appearance.value = choice
  unkept.value = !chooseAppearance(choice)
}

// The context, as its bar draws it, amber from half; and the week's usage,
// read by the clock every reader shares, so that its bar empties once its
// reset passes.
const context = computed(() => contextReading(props.context ?? null))
const half = computed(() => contextHalf(props.context ?? null))
const now = useNow()
const usage = computed(() => usageReading(store.drawnPercent(now.value)))
let stopFollowing: () => void = () => {}

// Which sections are open: none as Settings is opened, so that it is seen
// whole; and, back from the log, the one it was opened from.
const open = reactive({ agent: false, session: false, you: false, log: props.backFromLog })

onMounted(() => {
  void read()
  stopFollowing = followAppearance((choice) => {
    appearance.value = choice
    unkept.value = false
  })
  if (props.backFromLog) document.getElementById('open-log')?.focus()
})
onBeforeUnmount(() => stopFollowing())
// Reads the settings again on each settings notice, from any device.
watch(() => props.noticed, () => void read())

const agent = computed(() => props.names?.agent ?? '')
</script>

<template>
  <section
    data-testid="settings-panel"
    class="mx-auto max-w-column pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-[calc(env(safe-area-inset-bottom)+--spacing(8))] pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pointer-fine:pt-10 md:pointer-fine:pb-16"
    aria-labelledby="settings-title"
  >
    <h1 id="settings-title" class="font-heading text-2xl font-semibold wrap-anywhere md:pointer-fine:text-3xl" tabindex="-1">{{ W.settings.title }}</h1>

    <div data-testid="settings-sections" class="mt-6 flex flex-col gap-3">
      <CollapsibleSection id="settings-section-agent" v-model:open="open.agent" data-testid="settings-section" title-id="settings-agent">
        <template #title>{{ W.settings.agentHeading }}</template>
        <template #says>{{ W.settings.agentSays }}</template>
        <CardContent data-testid="profile" class="flex-row items-center">
          <AgentPortrait :name="agent" size="settings" :photo="names?.photo ?? null" />
          <dl class="min-w-0 flex-1">
            <dt data-testid="profile-label" class="text-sm text-muted-foreground">{{ W.settings.agent }}</dt>
            <dd data-testid="profile-name" class="text-xl font-semibold tracking-normal wrap-anywhere"><bdi>{{ agent }}</bdi></dd>
          </dl>
        </CardContent>
        <CardContent>
          <PauseSwitch />
        </CardContent>
        <ModelsGroup :noticed="props.noticed" />
        <!-- Connections draws its own groups of the card. -->
        <ConnectionsGroup :noticed="props.noticed" />
      </CollapsibleSection>

      <CollapsibleSection id="settings-section-session" v-model:open="open.session" data-testid="settings-section" title-id="settings-session">
        <template #title>{{ W.settings.sessionHeading }}</template>
        <template #says>{{ store.state.reportsUsage ? W.settings.sessionSaysUsage : W.settings.sessionSays }}</template>
        <CardContent data-testid="settings-context">
          <MeterBar data-testid="context-bar" :label="W.context.label" v-bind="context" :warn="half" />
          <p data-testid="settings-says" class="text-sm text-muted-foreground">{{ W.settings.contextResets }}</p>
          <MeterBar v-if="store.state.reportsUsage" data-testid="usage-bar" :label="W.settings.usage" v-bind="usage" />
        </CardContent>
      </CollapsibleSection>

      <CollapsibleSection id="settings-section-you" v-model:open="open.you" data-testid="settings-section" title-id="settings-you">
        <template #title>{{ W.settings.youHeading }}</template>
        <template #says>{{ W.settings.youSays }}</template>
        <CardContent>
          <!-- Each row: its label, and its value or control at its end, or
               under it where the two do not fit side by side. -->
          <dl data-testid="settings-user" class="flex min-h-target flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <dt class="text-base font-medium">{{ W.settings.user }}</dt>
            <dd class="min-w-0 wrap-anywhere"><bdi>{{ names?.user ?? '' }}</bdi></dd>
          </dl>
          <div class="flex min-h-target flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <span id="appearance-label" class="text-base font-medium">{{ W.settings.appearance }}</span>
            <RadioGroup data-testid="appearance" :model-value="appearance" aria-labelledby="appearance-label" @update:model-value="choose($event as Appearance)">
              <RadioGroupItem
                v-for="choice in APPEARANCES"
                :id="`appearance-${choice}`"
                :key="choice"
                :value="choice"
                :aria-describedby="unkept ? 'appearance-unkept' : undefined"
              >{{ APPEARANCE_WORDS[choice] }}</RadioGroupItem>
            </RadioGroup>
          </div>
          <p v-if="unkept" id="appearance-unkept" data-testid="settings-says" class="text-sm text-muted-foreground" role="status">{{ W.settings.appearanceUnkept }}</p>
        </CardContent>

        <CardContent as="section" data-testid="settings-permissions" aria-labelledby="settings-permissions">
          <CardTitle id="settings-permissions" as="h3" data-testid="settings-sub">{{ W.settings.permissionsHeading }}</CardTitle>
          <CardHeader>
            <CardTitle as="h4" data-testid="settings-subheading">{{ W.settings.grants }}</CardTitle>
            <CardDescription as="p" data-testid="settings-says">{{ W.settings.grantsSay }}</CardDescription>
          </CardHeader>
          <FieldError v-if="sentence">{{ sentence }}</FieldError>
          <p v-if="reading && !loaded" data-testid="settings-says" class="text-sm text-muted-foreground" role="status">{{ W.settings.reading }}</p>
          <ItemGroup v-if="grants.length" data-testid="grants">
            <Item v-for="grant in grants" :key="grant.id ?? JSON.stringify(grant)" data-testid="grant" align="center">
              <ItemText data-testid="grant-words"><WordsText :words="grantWords(grant)" capital />.</ItemText>
              <ItemActions>
                <Button data-testid="grant-remove" variant="outline" type="button" :disabled="!grant.id || removing[grant.id]" @click="remove(grant)">
                  {{ grant.id && removing[grant.id] ? W.settings.removing : W.settings.remove }}
                </Button>
              </ItemActions>
            </Item>
          </ItemGroup>
          <p v-else-if="loaded" data-testid="settings-says" class="text-sm text-muted-foreground">{{ W.settings.none }}</p>

          <Switch
            data-testid="every-shell-command"
            :model-value="everyShell"
            aria-describedby="shell-warning shell-change"
            :aria-disabled="switching || !loaded ? 'true' : undefined"
            :aria-busy="switching ? 'true' : undefined"
            @update:model-value="toggle"
          >
            {{ W.settings.shell }}<template #state>{{ everyShell ? W.settings.on : W.settings.off }}</template>
          </Switch>
          <!-- The warning, always shown in full, and under it when a change
               takes effect. -->
          <div data-testid="shell-risk" class="flex flex-col gap-4">
            <Alert variant="destructive" role="note">
              <TriangleAlertIcon />
              <AlertDescription><span id="shell-warning">{{ W.settings.risk }} {{ W.settings.checks }}</span></AlertDescription>
            </Alert>
            <p id="shell-change" class="text-sm text-muted-foreground">{{ W.settings.change }}</p>
          </div>
        </CardContent>
      </CollapsibleSection>

      <CollapsibleSection id="settings-section-log" v-model:open="open.log" data-testid="settings-section" title-id="settings-log">
        <template #title>{{ W.settings.logHeading }}</template>
        <template #says>
          <template v-if="agent">{{ W.settings.logSays[0] }}<bdi>{{ agent }}</bdi>{{ W.settings.logSays[1] }}</template>
          <template v-else>{{ W.settings.logSaysNoName }}</template>
        </template>
        <CardContent>
          <Button id="open-log" variant="outline" type="button" class="self-start" @click="emit('openLog')">{{ W.log.open }}</Button>
        </CardContent>
      </CollapsibleSection>
    </div>
  </section>
</template>
