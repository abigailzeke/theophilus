<script setup lang="ts">
// The kit's display parts, each under a heading of its name, and each
// state of a part in an element named data-testid="kit-<part>-<state>".
// Its words are placeholders, never the App's.
import { CheckIcon, CircleAlertIcon, ClockIcon, FileTextIcon, InfoIcon, Trash2Icon, TriangleAlertIcon } from '@lucide/vue'
import AgentPortrait from '@/components/AgentPortrait.vue'
import AppSeal from '@/components/AppSeal.vue'
import LogText from '@/components/LogText'
import MeterBar from '@/components/MeterBar.vue'
import MeterRing from '@/components/MeterRing.vue'
import Subject from '@/components/Subject'
import VisibleText from '@/components/VisibleText'
import WordsText from '@/components/WordsText'
import { Alert, AlertAction, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleSection, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'
import { Progress } from '@/components/ui/progress'
import { Spinner } from '@/components/ui/spinner'
import { store } from '@/app'

const SIZES = ['top', 'settings', 'opening', 'names', 'dialog', 'request'] as const
// A photo's version, as the names carry one.
const PHOTO = 'a'.repeat(32)
// A photo's version that failed to load, as a portrait notes it in the
// store: every portrait of it shows the initial, and asks for it no more.
const FAILED = 'b'.repeat(32)
store.photoFailed(FAILED)
// The meters' shares, in percent, as the ring and the bar take them.
const SHARES = [
  { state: '0', value: 0 },
  { state: 'half', value: 50 },
  { state: 'near-full', value: 94 },
  { state: 'full', value: 100 },
]
const TOOLS = ['first_tool', 'second_tool', 'third_tool']
// How much of a thing has gone, in percent, as the progress takes it.
const PROGRESS = [
  { state: '0', value: 0 },
  { state: 'half', value: 50 },
  { state: 'full', value: 100 },
]
// A hidden character, a foreign one and a line feed; then a text past the
// most a log entry shows, which LogText cuts and says so.
const CHARACTERS = 'A hidden\u202eone, a foreign \u0430 and a line\nfeed.'
const LONG = 'word '.repeat(801)
</script>

<template>
  <div class="flex flex-col gap-12">
    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Card</h2>
      <div data-testid="kit-card-default" class="max-w-column">
        <Card>
          <CardContent>
            <CardHeader>
              <CardTitle>A group</CardTitle>
              <CardDescription>A line about the group.</CardDescription>
            </CardHeader>
            <p>What the group holds.</p>
          </CardContent>
        </Card>
      </div>
      <div data-testid="kit-card-sections" class="max-w-column">
        <Card>
          <CardContent as="section" aria-labelledby="kit-card-first-section">
            <CardHeader>
              <CardTitle id="kit-card-first-section" as="h3">A first section</CardTitle>
              <CardDescription as="p">A line about the first section.</CardDescription>
            </CardHeader>
            <p>What the first section holds.</p>
          </CardContent>
          <CardContent as="section" aria-labelledby="kit-card-second-section">
            <CardTitle id="kit-card-second-section" as="h3">A second section</CardTitle>
            <p>What the second section holds.</p>
          </CardContent>
        </Card>
      </div>
      <!-- A card drawn as a fieldset, as the content a collapsible opens,
           as the log's filter is drawn. -->
      <div data-testid="kit-card-fieldset" class="max-w-column">
        <Collapsible default-open>
          <CollapsibleContent as-child>
            <Card as="fieldset" class="min-w-0 divide-y-0 p-4">
              <legend class="font-semibold">A group of choices</legend>
              <p>Its choices, with nothing between them.</p>
              <p>Its last choice.</p>
            </Card>
          </CollapsibleContent>
        </Collapsible>
      </div>
      <div data-testid="kit-card-groups" class="max-w-column">
        <Card>
          <CardContent>
            <CardHeader>
              <CardTitle>A first group</CardTitle>
              <CardDescription>A line about the first group.</CardDescription>
            </CardHeader>
            <p>What the first group holds.</p>
          </CardContent>
          <CardContent>
            <CardHeader>
              <CardTitle>A second group</CardTitle>
            </CardHeader>
            <p>What the second group holds.</p>
            <CardFooter>
              <Button variant="outline">An action</Button>
              <Button variant="outline">Another</Button>
            </CardFooter>
          </CardContent>
        </Card>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Badge</h2>
      <div class="flex flex-wrap items-center gap-3">
        <span data-testid="kit-badge-default"><Badge><CheckIcon aria-hidden="true" />Well</Badge></span>
        <span data-testid="kit-badge-warning"><Badge variant="warning"><TriangleAlertIcon aria-hidden="true" />Wanting</Badge></span>
        <span data-testid="kit-badge-destructive"><Badge variant="destructive"><CircleAlertIcon aria-hidden="true" />Failed</Badge></span>
        <span data-testid="kit-badge-quiet"><Badge variant="quiet"><ClockIcon aria-hidden="true" />Waiting</Badge></span>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Alert</h2>
      <div data-testid="kit-alert-default" class="max-w-column">
        <Alert role="status"><InfoIcon aria-hidden="true" /><AlertDescription>A plain band of news, in the text's own colour.</AlertDescription></Alert>
      </div>
      <div data-testid="kit-alert-destructive" class="max-w-column">
        <Alert variant="destructive" role="alert"><CircleAlertIcon aria-hidden="true" /><AlertDescription>A soft red band, with dark words and a red icon.</AlertDescription></Alert>
      </div>
      <div data-testid="kit-alert-warning" class="max-w-column">
        <Alert variant="warning" role="status"><TriangleAlertIcon aria-hidden="true" /><AlertDescription>An amber band, for news that waits its turn.</AlertDescription></Alert>
      </div>
      <div data-testid="kit-alert-quiet" class="max-w-column">
        <Alert variant="quiet" role="note"><InfoIcon aria-hidden="true" /><AlertDescription>A quiet band, for words that stand on their own.</AlertDescription></Alert>
      </div>
      <div data-testid="kit-alert-note" class="max-w-column">
        <Alert variant="destructive" role="note"><TriangleAlertIcon aria-hidden="true" /><AlertDescription>A soft red band of words that stand on their own, as a warning beside a setting is.</AlertDescription></Alert>
      </div>
      <div data-testid="kit-alert-action" class="max-w-column">
        <Alert variant="destructive" role="alert">
          <CircleAlertIcon aria-hidden="true" />
          <AlertDescription>A band with an action at its end.</AlertDescription>
          <AlertAction><Button variant="outline">Again</Button></AlertAction>
        </Alert>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Collapsible</h2>
      <!-- Under each trigger, the board's gap of 4 under "2 tools", which
           its caller leaves and the part does not. -->
      <div data-testid="kit-collapsible-closed" class="max-w-column p-2">
        <Collapsible>
          <CollapsibleTrigger>3 things</CollapsibleTrigger>
          <CollapsibleContent class="mt-1">
            <ul class="flex flex-wrap gap-1.5 text-sm">
              <li v-for="tool in TOOLS" :key="tool" class="font-mono">{{ tool }}</li>
            </ul>
          </CollapsibleContent>
        </Collapsible>
      </div>
      <div data-testid="kit-collapsible-open" class="max-w-column p-2">
        <Collapsible default-open>
          <CollapsibleTrigger>3 things</CollapsibleTrigger>
          <CollapsibleContent class="mt-1">
            <ul class="flex flex-wrap gap-1.5 text-sm">
              <li v-for="tool in TOOLS" :key="tool" class="font-mono">{{ tool }}</li>
            </ul>
          </CollapsibleContent>
        </Collapsible>
      </div>
      <div data-testid="kit-collapsible-section-closed" class="max-w-column p-2">
        <CollapsibleSection>
          <template #title>A section</template>
          <template #says>A line about what the section holds.</template>
          <CardContent>What the section holds.</CardContent>
        </CollapsibleSection>
      </div>
      <div data-testid="kit-collapsible-section-open" class="max-w-column p-2">
        <CollapsibleSection :open="true" heading="h3">
          <template #title>A section</template>
          <template #says>A line about what the section holds.</template>
          <CardContent>Its first group.</CardContent>
          <CardContent>Its second group.</CardContent>
        </CollapsibleSection>
      </div>
      <div data-testid="kit-collapsible-child" class="max-w-column p-2">
        <Collapsible>
          <CollapsibleTrigger as-child>
            <button type="button" class="flex min-h-target w-full items-center gap-3 rounded-md px-4 py-3 text-left hover:bg-accent">
              <span class="flex min-w-0 flex-1 flex-col gap-1">
                <span class="text-xs text-muted-foreground">A row's first line</span>
                <span class="text-sm">A row that opens, given as the trigger</span>
              </span>
              <CollapsibleChevron class="text-muted-foreground" />
            </button>
          </CollapsibleTrigger>
          <CollapsibleContent class="mt-1">
            <p class="px-4 pb-3 text-sm">What the row holds.</p>
          </CollapsibleContent>
        </Collapsible>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Item</h2>
      <div data-testid="kit-item-actions" class="max-w-column">
        <Card>
          <CardContent>
            <ItemGroup>
              <Item>
                <ItemContent>
                  <ItemTitle>A first item</ItemTitle>
                  <ItemDescription>A line about the first item.</ItemDescription>
                  <Badge><CheckIcon aria-hidden="true" />Well</Badge>
                </ItemContent>
                <ItemActions><Button variant="outline">An action</Button></ItemActions>
              </Item>
              <Item>
                <ItemContent>
                  <ItemTitle>A second item</ItemTitle>
                  <ItemDescription>A longer line about the second item, which goes on until it has to wrap onto a second line on a phone.</ItemDescription>
                </ItemContent>
                <ItemActions><Button variant="outline">An action</Button></ItemActions>
              </Item>
            </ItemGroup>
          </CardContent>
        </Card>
      </div>
      <div data-testid="kit-item-words" class="max-w-column">
        <Card>
          <CardContent>
            <ItemGroup>
              <Item align="center">
                <ItemText>A row of plain words, with <Subject text="a-subject" /> in them.</ItemText>
                <ItemActions><Button variant="outline">An action</Button></ItemActions>
              </Item>
              <Item align="center">
                <ItemText>Another row of plain words, long enough to wrap onto a second line on a phone.</ItemText>
                <ItemActions><Button variant="outline">An action</Button></ItemActions>
              </Item>
            </ItemGroup>
          </CardContent>
        </Card>
      </div>
      <div data-testid="kit-item-link" class="max-w-column">
        <Card>
          <CardContent>
            <ItemGroup>
              <Item>
                <ItemContent>
                  <ItemTitle>An item with a link</ItemTitle>
                  <ItemDescription>Its line goes on to <a href="https://example.com/" target="_blank" rel="noopener noreferrer">an address</a>, and ends.</ItemDescription>
                </ItemContent>
              </Item>
            </ItemGroup>
          </CardContent>
        </Card>
      </div>
      <div data-testid="kit-item-plain" class="max-w-column">
        <Card>
          <CardContent>
            <ItemGroup>
              <Item>
                <ItemContent>
                  <ItemTitle>An item alone</ItemTitle>
                  <ItemDescription>A line about it, and nothing to do.</ItemDescription>
                </ItemContent>
              </Item>
            </ItemGroup>
          </CardContent>
        </Card>
      </div>
      <!-- Rows that are each a link, from the row's start to its action,
           in a card of no padding of its own, as a list of files is; and
           one that leads nowhere, in the same place. -->
      <div data-testid="kit-item-row-link" class="max-w-column">
        <Card>
          <ItemGroup as="ol">
            <Item v-for="row in ['first', 'second', 'third']" :key="row" align="center" class="gap-x-1 py-0 pr-2">
              <ItemLink :as="row === 'third' ? 'div' : 'a'" :href="row === 'third' ? undefined : `#kit-row-${row}`" class="py-3 pr-2 pl-4">
                <FileTextIcon class="size-icon shrink-0 text-muted-foreground" aria-hidden="true" />
                <ItemContent>
                  <ItemTitle>{{ { first: 'A row that is a link', second: 'Another row, whose line goes on until it wraps onto a second line on a phone', third: 'A row that leads nowhere' }[row] }}</ItemTitle>
                  <ItemDescription>A line about where it leads.</ItemDescription>
                </ItemContent>
              </ItemLink>
              <ItemActions>
                <Button variant="outline" size="round" :aria-label="`An action of the ${row} row`"><Trash2Icon aria-hidden="true" /></Button>
              </ItemActions>
            </Item>
          </ItemGroup>
        </Card>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Portrait</h2>
      <div class="flex flex-wrap items-end gap-6">
        <template v-for="size in SIZES" :key="size">
          <span :data-testid="`kit-portrait-${size}`" class="inline-flex"><AgentPortrait name="Rowan" :size="size" :photo="null" /></span>
          <span :data-testid="`kit-portrait-${size}-photo`" class="inline-flex"><AgentPortrait name="Rowan" :size="size" :photo="PHOTO" /></span>
        </template>
        <span data-testid="kit-portrait-failed" class="inline-flex"><AgentPortrait name="Rowan" size="top" :photo="FAILED" /></span>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Meter ring</h2>
      <div class="flex flex-wrap items-center gap-6">
        <span v-for="{ state, value } in SHARES" :key="state" :data-testid="`kit-meter-ring-${state}`" class="inline-flex">
          <MeterRing label="Share" :value="value" :says="`${value}%`" />
        </span>
        <span data-testid="kit-meter-ring-warn" class="inline-flex"><MeterRing label="Share" :value="50" says="50%" warn /></span>
        <span data-testid="kit-meter-ring-none" class="inline-flex"><MeterRing label="Share" :value="null" says="Nothing yet" /></span>
        <!-- Named, where the label is short for the name. -->
        <span data-testid="kit-meter-ring-named" class="inline-flex"><MeterRing label="Share" name="A share by name" :value="50" says="50%" /></span>
        <span data-testid="kit-meter-ring-named-none" class="inline-flex"><MeterRing label="Share" name="A share by name" :value="null" says="Nothing yet" /></span>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Meter bar</h2>
      <div v-for="{ state, value } in SHARES" :key="state" :data-testid="`kit-meter-bar-${state}`" class="max-w-column">
        <MeterBar label="A share" :value="value" :says="`${value}%`" />
      </div>
      <div data-testid="kit-meter-bar-warn" class="max-w-column">
        <MeterBar label="A share" :value="50" says="50%" warn />
      </div>
      <div data-testid="kit-meter-bar-under-one" class="max-w-column">
        <MeterBar label="A share" :value="0" :filled="1" says="Under 1%" />
      </div>
      <div data-testid="kit-meter-bar-none" class="max-w-column">
        <MeterBar label="A share" :value="null" says="Nothing yet" />
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Seal</h2>
      <div class="flex flex-wrap items-center gap-6">
        <span data-testid="kit-seal-tile" class="inline-flex"><AppSeal tile /></span>
        <p data-testid="kit-seal-line" class="font-heading text-sm text-muted-foreground"><AppSeal line />A line of the App's own.</p>
        <p data-testid="kit-seal-line-warning" class="font-heading text-sm text-warning"><AppSeal line class="text-warning" />A line of the App's, in its warning.</p>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Spinner</h2>
      <!-- Room round each state for the corners of its spinner's turn. -->
      <div class="flex flex-wrap items-center gap-6">
        <span data-testid="kit-spinner-default" class="inline-flex p-1"><Spinner /></span>
        <p data-testid="kit-spinner-words" class="p-1 text-xs text-muted-foreground"><Spinner class="mr-1 inline align-text-bottom" />Something happening…</p>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Progress</h2>
      <!-- Room round each state, as round the spinner's. -->
      <div class="flex flex-wrap items-center gap-6">
        <span v-for="{ state, value } in PROGRESS" :key="state" :data-testid="`kit-progress-${state}`" class="inline-flex p-1"><Progress :model-value="value" label="A thing on its way" /></span>
      </div>
    </section>

    <section class="flex flex-col gap-4">
      <h2 class="text-2xl font-semibold">Marks</h2>
      <p data-testid="kit-marks-characters" class="max-w-column text-sm">
        <VisibleText :text="CHARACTERS" ascii />
      </p>
      <p data-testid="kit-marks-words" class="max-w-column text-sm">
        <WordsText :words="[{ text: 'Ran ' }, { subject: 'a command' }, { text: ' with ' }, { mark: 'hidden' }, { text: ' in it.' }]" />
      </p>
      <p data-testid="kit-marks-cut" class="max-w-column text-sm">
        <LogText :text="LONG" />
      </p>
    </section>
  </div>
</template>
