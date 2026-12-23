<script setup lang="ts">
// The kit's controls, each under a heading of its name, each state in an
// element named kit-<part>-<state>. Its words are placeholders. A focused
// control and the open menu are reached by e2e/kit.mjs, which drives it.
import { ArrowUpIcon, ChevronDownIcon, SettingsIcon, XIcon } from '@lucide/vue'
import { ref } from 'vue'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSeparator,
  FieldSet,
} from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { ShareControl } from '@/components/ui/share'
import { Switch } from '@/components/ui/switch'
import SettingsIndex from '@/components/SettingsIndex.vue'
import { Textarea } from '@/components/ui/textarea'

const CHOICES = ['One', 'Two', 'Three']

const switchedOff = ref(false)
const switchedHeld = ref(false)
const switchedOn = ref(true)
const segment = ref('One')
const fieldSegment = ref('A longer choice')
const typed = ref('')
const filled = ref('Words')
const selected = ref('One')
const errorSelected = ref('Two')
const smallSelected = ref('One')
const refused = ref(0)
const endSegment = ref('Two')
const horizontalSelected = ref('One')
const groupSelected = ref('One')
const heldSelected = ref('One')
const uncontrolledChosen = ref(0)
const chosen = ref('One')
const fieldTyped = ref('')
const INDEX = [
  { key: 'first', label: 'First' },
  { key: 'second', label: 'Second' },
  { key: 'third', label: 'Third' },
] as const
const atIndex = ref<(typeof INDEX)[number]['key']>('first')
const lines = ref('')
const twoLines = ref('A line\nAnother line')
// What a form of an input and a textarea sent, as soon as it was sent.
const formWords = ref('')
const formLines = ref('')
const sent = ref('')
// More lines than the textarea grows to show.
const manyLines = ref(Array.from({ length: 12 }, (_, at) => `Line ${at + 1}`).join('\n'))
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">button</h2>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-button-default" class="flex flex-col items-start gap-2 p-2">
          <Button>Continue</Button>
          <p class="text-xs text-muted-foreground">default</p>
        </div>
        <div data-testid="kit-button-outline" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline">Retry</Button>
          <p class="text-xs text-muted-foreground">outline</p>
        </div>
        <div data-testid="kit-button-ghost" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost">Back</Button>
          <p class="text-xs text-muted-foreground">ghost</p>
        </div>
        <div data-testid="kit-button-round" class="flex flex-col items-start gap-2 p-2">
          <Button size="round" title="Send">
            <ArrowUpIcon />
            <span class="sr-only">Send</span>
          </Button>
          <p class="text-xs text-muted-foreground">round</p>
        </div>
        <div data-testid="kit-button-round-outline" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" size="round" title="Settings">
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round outline</p>
        </div>
        <div data-testid="kit-button-round-ghost" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" size="round" title="Settings">
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round ghost</p>
        </div>
        <div data-testid="kit-button-slim" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" size="slim">Back</Button>
          <p class="text-xs text-muted-foreground">slim ghost</p>
        </div>
        <div data-testid="kit-button-round-small" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" size="round-small" title="Remove">
            <XIcon />
            <span class="sr-only">Remove</span>
          </Button>
          <p class="text-xs text-muted-foreground">round small</p>
        </div>
        <div data-testid="kit-button-figure" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" size="figure" aria-label="A figure"><span class="size-10 rounded-full bg-primary-subtle" /></Button>
          <p class="text-xs text-muted-foreground">figure</p>
        </div>
      </div>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-button-default-held" class="flex flex-col items-start gap-2 p-2">
          <Button disabled>Continue</Button>
          <p class="text-xs text-muted-foreground">default, held</p>
        </div>
        <div data-testid="kit-button-outline-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" disabled>Retry</Button>
          <p class="text-xs text-muted-foreground">outline, held</p>
        </div>
        <div data-testid="kit-button-ghost-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" disabled>Back</Button>
          <p class="text-xs text-muted-foreground">ghost, held</p>
        </div>
        <div data-testid="kit-button-round-held" class="flex flex-col items-start gap-2 p-2">
          <Button size="round" title="Send" disabled>
            <ArrowUpIcon />
            <span class="sr-only">Send</span>
          </Button>
          <p class="text-xs text-muted-foreground">round, held</p>
        </div>
        <div data-testid="kit-button-round-outline-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" size="round" title="Settings" disabled>
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round outline, held</p>
        </div>
        <div data-testid="kit-button-round-ghost-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" size="round" title="Settings" disabled>
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round ghost, held</p>
        </div>
      </div>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-button-default-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button aria-disabled="true">Continue</Button>
          <p class="text-xs text-muted-foreground">default, held by aria-disabled</p>
        </div>
        <div data-testid="kit-button-outline-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" aria-disabled="true">Retry</Button>
          <p class="text-xs text-muted-foreground">outline, held by aria-disabled</p>
        </div>
        <div data-testid="kit-button-ghost-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" aria-disabled="true">Back</Button>
          <p class="text-xs text-muted-foreground">ghost, held by aria-disabled</p>
        </div>
        <div data-testid="kit-button-round-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button size="round" title="Send" aria-disabled="true">
            <ArrowUpIcon />
            <span class="sr-only">Send</span>
          </Button>
          <p class="text-xs text-muted-foreground">round, held by aria-disabled</p>
        </div>
        <div data-testid="kit-button-round-outline-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" size="round" title="Settings" aria-disabled="true">
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round outline, held by aria-disabled</p>
        </div>
        <div data-testid="kit-button-round-ghost-aria-held" class="flex flex-col items-start gap-2 p-2">
          <Button variant="ghost" size="round" title="Settings" aria-disabled="true">
            <SettingsIcon />
            <span class="sr-only">Settings</span>
          </Button>
          <p class="text-xs text-muted-foreground">round ghost, held by aria-disabled</p>
        </div>
      </div>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-button-tall" class="flex flex-col items-start gap-2 p-2">
          <Button size="tall">Allow</Button>
          <p class="text-xs text-muted-foreground">tall</p>
        </div>
        <div data-testid="kit-button-tall-outline" class="flex flex-col items-start gap-2 p-2">
          <Button variant="outline" size="tall">Deny</Button>
          <p class="text-xs text-muted-foreground">tall outline</p>
        </div>
        <div data-testid="kit-button-tall-held" class="flex flex-col items-start gap-2 p-2">
          <Button size="tall" disabled>Allow</Button>
          <p class="text-xs text-muted-foreground">tall, held</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">share</h2>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-share-round" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="share" aria-label="Share notes.txt" />
          <p class="text-xs text-muted-foreground">round, to the share sheet</p>
        </div>
        <div data-testid="kit-share-round-tab" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="tab" aria-label="Open notes.txt in a new tab" />
          <p class="text-xs text-muted-foreground">round, to a new tab</p>
        </div>
        <div data-testid="kit-share-words" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="share" size="default">Share</ShareControl>
          <p class="text-xs text-muted-foreground">with words, to the share sheet</p>
        </div>
        <div data-testid="kit-share-words-tab" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="tab" size="default">Open in a new tab</ShareControl>
          <p class="text-xs text-muted-foreground">with words, to a new tab</p>
        </div>
      </div>
      <div class="flex flex-wrap items-start gap-4">
        <div data-testid="kit-share-round-waiting" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="share" :ready="false" aria-label="Share notes.txt" />
          <p class="text-xs text-muted-foreground">round, not ready</p>
        </div>
        <div data-testid="kit-share-words-waiting" class="flex flex-col items-start gap-2 p-2">
          <ShareControl href="/kit-share.txt" opens="share" size="default" :ready="false">Share</ShareControl>
          <p class="text-xs text-muted-foreground">with words, not ready</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">dropdown-menu</h2>
      <div data-testid="kit-dropdown-menu-rest" class="flex flex-col items-start gap-2 p-2">
        <DropdownMenu>
          <DropdownMenuTrigger as-child>
            <Button variant="ghost" class="gap-1 pr-2 pl-3 text-muted-foreground">
              <bdi>{{ chosen }}</bdi>
              <ChevronDownIcon />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent data-testid="kit-dropdown-menu-opened" class="w-70">
            <DropdownMenuRadioGroup v-model="chosen">
              <DropdownMenuLabel>Choices</DropdownMenuLabel>
              <DropdownMenuRadioItem v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
            <DropdownMenuSeparator />
            <p class="px-3 pt-1 pb-1 text-xs text-muted-foreground">A line under the choices.</p>
          </DropdownMenuContent>
        </DropdownMenu>
        <p class="text-xs text-muted-foreground">rest</p>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">field</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-field-rest" class="flex flex-col gap-2 p-2">
          <Field>
            <FieldLabel for="kit-field-rest-input">Name</FieldLabel>
            <FieldDescription>A line that says what the field is for.</FieldDescription>
            <Input id="kit-field-rest-input" v-model="fieldTyped" placeholder="Placeholder" />
            <FieldDescription class="text-xs">A hint under the field.</FieldDescription>
          </Field>
          <p class="text-xs text-muted-foreground">rest</p>
        </div>
        <div data-testid="kit-field-error" class="flex flex-col gap-2 p-2">
          <Field>
            <FieldLabel for="kit-field-error-input">Name</FieldLabel>
            <Input id="kit-field-error-input" aria-invalid="true" aria-describedby="kit-field-error-says" />
            <FieldError id="kit-field-error-says">Enter a name.</FieldError>
          </Field>
          <p class="text-xs text-muted-foreground">with an error</p>
        </div>
        <div data-testid="kit-field-error-described" class="flex flex-col gap-2 p-2">
          <Field>
            <FieldLabel for="kit-field-error-described-input">Name</FieldLabel>
            <Input id="kit-field-error-described-input" aria-invalid="true" aria-describedby="kit-field-error-described-says" />
            <FieldError id="kit-field-error-described-says" :alert="false">Enter a name.</FieldError>
          </Field>
          <p class="text-xs text-muted-foreground">with an error its field names, no alert</p>
        </div>
        <div data-testid="kit-field-held" class="flex flex-col gap-2 p-2">
          <Field>
            <FieldLabel for="kit-field-held-input">Name</FieldLabel>
            <FieldDescription>A line that says what the field is for.</FieldDescription>
            <Input id="kit-field-held-input" default-value="Words" disabled />
          </Field>
          <p class="text-xs text-muted-foreground">held</p>
        </div>
        <div data-testid="kit-field-horizontal" class="flex flex-col gap-2 p-2">
          <Field orientation="horizontal">
            <FieldLabel for="kit-field-horizontal-select">Choice</FieldLabel>
            <NativeSelect id="kit-field-horizontal-select" v-model="horizontalSelected" size="sm">
              <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
            </NativeSelect>
          </Field>
          <p class="text-xs text-muted-foreground">horizontal, a label beside a small select</p>
        </div>
        <div data-testid="kit-field-group" class="flex flex-col gap-2 p-2">
          <FieldGroup>
            <Field>
              <FieldLabel for="kit-field-group-first">First</FieldLabel>
              <Input id="kit-field-group-first" placeholder="Placeholder" />
            </Field>
            <FieldSeparator />
            <Field>
              <FieldLabel for="kit-field-group-second">Second</FieldLabel>
              <NativeSelect id="kit-field-group-second" v-model="groupSelected">
                <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
              </NativeSelect>
            </Field>
          </FieldGroup>
          <p class="text-xs text-muted-foreground">a group, with a separator</p>
        </div>
        <div data-testid="kit-field-set-label" class="flex flex-col gap-2 p-2">
          <FieldSet>
            <FieldLegend id="kit-field-set-label-legend" variant="label">Kind</FieldLegend>
            <RadioGroup v-model="fieldSegment" aria-labelledby="kit-field-set-label-legend">
              <RadioGroupItem v-for="choice in ['A longer choice', 'Short']" :key="choice" :value="choice">{{ choice }}</RadioGroupItem>
            </RadioGroup>
          </FieldSet>
          <p class="text-xs text-muted-foreground">a set, its legend as a label</p>
        </div>
        <div data-testid="kit-field-set-legend" class="flex flex-col gap-2 p-2">
          <FieldSet>
            <FieldLegend>Several</FieldLegend>
            <Field>
              <FieldLabel for="kit-field-set-first">First</FieldLabel>
              <Input id="kit-field-set-first" placeholder="Placeholder" />
            </Field>
            <Field>
              <FieldLabel for="kit-field-set-second">Second</FieldLabel>
              <Input id="kit-field-set-second" placeholder="Placeholder" />
            </Field>
          </FieldSet>
          <p class="text-xs text-muted-foreground">a set, its legend as a heading</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">input</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-input-rest" class="flex flex-col gap-2 p-2">
          <Input v-model="typed" aria-label="Sample" placeholder="Placeholder" />
          <p class="text-xs text-muted-foreground">rest</p>
        </div>
        <div data-testid="kit-input-filled" class="flex flex-col gap-2 p-2">
          <Input v-model="filled" aria-label="Sample" />
          <p class="text-xs text-muted-foreground">filled</p>
        </div>
        <div data-testid="kit-input-error" class="flex flex-col gap-2 p-2">
          <Input aria-label="Sample" aria-invalid="true" default-value="Words" />
          <p class="text-xs text-muted-foreground">with an error</p>
        </div>
        <div data-testid="kit-input-held" class="flex flex-col gap-2 p-2">
          <Input aria-label="Sample" default-value="Words" disabled />
          <p class="text-xs text-muted-foreground">held</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">textarea</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-textarea-rest" class="flex flex-col gap-2 p-2">
          <Textarea v-model="lines" aria-label="Sample" placeholder="Placeholder" />
          <p class="text-xs text-muted-foreground">rest</p>
        </div>
        <div data-testid="kit-textarea-filled" class="flex flex-col gap-2 p-2">
          <Textarea v-model="twoLines" aria-label="Sample" class="font-mono" />
          <p class="text-xs text-muted-foreground">two lines, in monospace</p>
        </div>
        <div data-testid="kit-textarea-tall" class="flex flex-col gap-2 p-2">
          <Textarea v-model="manyLines" aria-label="Sample" />
          <p class="text-xs text-muted-foreground">twelve lines, stopped at eight</p>
        </div>
        <div data-testid="kit-textarea-error" class="flex flex-col gap-2 p-2">
          <Textarea aria-label="Sample" aria-invalid="true" default-value="Words" />
          <p class="text-xs text-muted-foreground">with an error</p>
        </div>
        <div data-testid="kit-textarea-held" class="flex flex-col gap-2 p-2">
          <Textarea aria-label="Sample" default-value="Words" disabled />
          <p class="text-xs text-muted-foreground">held</p>
        </div>
        <div data-testid="kit-textarea-held-tall" class="flex flex-col gap-2 p-2">
          <Textarea aria-label="Sample" :default-value="manyLines" disabled />
          <p class="text-xs text-muted-foreground">held, with more lines than it shows</p>
        </div>
        <div data-testid="kit-textarea-form" class="flex flex-col gap-2 p-2">
          <form class="flex flex-col gap-2" @submit.prevent="sent = `${formWords} | ${formLines}`">
            <Input v-model="formWords" aria-label="Sample" />
            <Textarea v-model="formLines" aria-label="Sample" />
          </form>
          <output class="text-sm">{{ sent }}</output>
          <p class="text-xs text-muted-foreground">an input and a textarea in a form, sent in the task their words are set in</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">native-select</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-native-select-rest" class="flex flex-col gap-2 p-2">
          <NativeSelect v-model="selected" aria-label="Sample">
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">rest</p>
        </div>
        <div data-testid="kit-native-select-error" class="flex flex-col gap-2 p-2">
          <NativeSelect v-model="errorSelected" aria-label="Sample" aria-invalid="true">
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">with an error</p>
        </div>
        <div data-testid="kit-native-select-refused" class="flex flex-col gap-2 p-2">
          <NativeSelect model-value="One" aria-label="Sample" :data-refused="refused" @update:model-value="refused += 1">
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">its owner takes no choice</p>
        </div>
        <div data-testid="kit-native-select-uncontrolled" class="flex flex-col gap-2 p-2">
          <NativeSelect aria-label="Sample" :data-chosen="uncontrolledChosen" @change="uncontrolledChosen += 1">
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">given no value</p>
        </div>
        <div data-testid="kit-native-select-held" class="flex flex-col gap-2 p-2">
          <NativeSelect v-model="heldSelected" aria-label="Sample" disabled>
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">held</p>
        </div>
        <div data-testid="kit-native-select-small" class="flex flex-col gap-2 p-2">
          <NativeSelect v-model="smallSelected" size="sm" aria-label="Sample">
            <NativeSelectOption v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</NativeSelectOption>
          </NativeSelect>
          <p class="text-xs text-muted-foreground">small, in a row of filters</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">switch</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-switch-off" class="flex flex-col gap-2 p-2">
          <Switch v-model="switchedOff">
            A setting
            <template #state>{{ switchedOff ? 'On' : 'Off' }}</template>
          </Switch>
          <p class="text-xs text-muted-foreground">off</p>
        </div>
        <div data-testid="kit-switch-on" class="flex flex-col gap-2 p-2">
          <Switch v-model="switchedOn">
            A setting
            <template #state>{{ switchedOn ? 'On' : 'Off' }}</template>
          </Switch>
          <p class="text-xs text-muted-foreground">on</p>
        </div>
        <div data-testid="kit-switch-held" class="flex flex-col gap-2 p-2">
          <Switch :model-value="false" disabled>
            A setting
            <template #state>Off</template>
          </Switch>
          <p class="text-xs text-muted-foreground">off, held</p>
        </div>
        <div data-testid="kit-switch-aria-held" class="flex flex-col gap-2 p-2">
          <Switch v-model="switchedHeld" aria-disabled="true">
            A setting
            <template #state>{{ switchedHeld ? 'On' : 'Off' }}</template>
          </Switch>
          <p class="text-xs text-muted-foreground">off, held by aria-disabled</p>
        </div>
        <div data-testid="kit-switch-held-on" class="flex flex-col gap-2 p-2">
          <Switch :model-value="true" disabled>
            A setting
            <template #state>On</template>
          </Switch>
          <p class="text-xs text-muted-foreground">on, held</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">radio-group</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-radio-group-rest" class="flex flex-col gap-2 p-2">
          <RadioGroup v-model="segment" aria-label="Sample">
            <RadioGroupItem v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</RadioGroupItem>
          </RadioGroup>
          <p class="text-xs text-muted-foreground">one chosen</p>
        </div>
        <div data-testid="kit-radio-group-home-end" class="flex flex-col gap-2 p-2">
          <RadioGroup v-model="endSegment" aria-label="Sample">
            <RadioGroupItem v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</RadioGroupItem>
          </RadioGroup>
          <p class="text-xs text-muted-foreground">Home and End choose</p>
        </div>
        <div data-testid="kit-radio-group-held" class="flex flex-col gap-2 p-2">
          <RadioGroup model-value="Two" aria-label="Sample" disabled>
            <RadioGroupItem v-for="choice in CHOICES" :key="choice" :value="choice">{{ choice }}</RadioGroupItem>
          </RadioGroup>
          <p class="text-xs text-muted-foreground">held</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">settings-index</h2>
      <div data-testid="kit-settings-index-rest" class="flex w-48 flex-col gap-2 p-2">
        <SettingsIndex label="Sample sections" :sections="INDEX" :current="atIndex" @move="atIndex = $event" />
        <p class="text-xs text-muted-foreground">the first current</p>
      </div>
    </section>
  </div>
</template>
