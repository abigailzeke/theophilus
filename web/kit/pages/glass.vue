<script setup lang="ts">
// The kit's glass, its pane of glass and its scroll edge, over the least
// favourable thing that can pass beneath them, black in light and white in dark,
// each state in an element named kit-<state>: one control with a circle, a name
// and a line, as wide as they are and cut to their place; a few controls side by
// side, at rest, filled with the warning's amber, held, and the share control;
// one round control alone; one with words; one whose line has a spinner before
// it; the pane, with a field that is empty and one that holds words, quiet words,
// controls that have it for their ground, one of them held, and one that fills
// itself; and the edge a view scrolls under, its upper one and its lower, over
// lines of words. Its words are placeholders. e2e/kit/glass.mjs drives it.
import { ArrowDownIcon, ArrowUpIcon, ChevronLeftIcon, PlusIcon, RotateCwIcon, SettingsIcon } from '@lucide/vue'
import AgentPortrait from '@/components/AgentPortrait.vue'
import { Button } from '@/components/ui/button'
import { Glass, GlassPane } from '@/components/ui/glass'
import { ScrollEdge } from '@/components/ui/scroll-edge'
import { ShareControl } from '@/components/ui/share'
import { Spinner } from '@/components/ui/spinner'

const UNDER = 'absolute inset-0 bg-[#000] dark:bg-[#fff]'
const NAMED = 'min-w-0 shrink justify-start gap-1.25 pr-3 pl-1 text-left font-normal'
const FIELD = 'block min-h-target w-full resize-none bg-transparent px-4 py-2.5 text-field outline-none placeholder:text-glass-quiet'
const EDGES = [
  { state: 'scroll-edge', edge: 'top', at: 'top-0' },
  { state: 'scroll-edge-lower', edge: 'bottom', at: 'bottom-0' },
] as const
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">glass</h2>
      <div class="flex flex-col gap-4">
        <div data-testid="kit-glass-named" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button :class="NAMED">
                <AgentPortrait name="Rowan" size="top" :photo="null" />
                <span class="min-w-0">
                  <span class="block text-base/5 font-semibold">Rowan</span>
                  <span class="block text-xs">A line under it</span>
                </span>
              </Button>
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">one control, a circle with an initial and two lines in it</p>
        </div>
        <div data-testid="kit-glass-named-long" class="flex flex-col gap-2 p-2">
          <div class="relative w-64 px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button :class="NAMED">
                <AgentPortrait name="Rowan" size="top" :photo="null" />
                <span class="min-w-0">
                  <span class="block truncate text-base/5 font-semibold">A name of more letters than its place holds</span>
                  <span class="block truncate text-xs">A line of more words than its place holds</span>
                </span>
              </Button>
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">no wider than its place</p>
        </div>
        <div data-testid="kit-glass-controls" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button size="round" aria-label="Settings"><SettingsIcon /></Button>
              <Button size="round" aria-label="Update" class="text-warning-fill-foreground before:bg-warning-fill hover:text-warning-fill-foreground hover:before:bg-warning-fill focus-visible:text-warning active:text-warning-fill-foreground active:before:bg-warning-fill"><RotateCwIcon /></Button>
              <Button size="round" aria-label="Update, held" aria-disabled="true"><RotateCwIcon /></Button>
              <ShareControl href="/kit-share.txt" opens="share" aria-label="Share notes.txt" />
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">round controls side by side: at rest, filled with amber, held, and the share control</p>
        </div>
        <div data-testid="kit-glass-control" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button size="round" aria-label="Jump"><ArrowDownIcon /></Button>
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">one round control</p>
        </div>
        <div data-testid="kit-glass-words" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button class="gap-1 pr-4 pl-2 text-base font-semibold"><ChevronLeftIcon class="size-icon" />Back</Button>
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">one control with words</p>
        </div>
        <div data-testid="kit-glass-spinner" class="flex flex-col gap-2 p-2">
          <div class="relative px-4 py-3">
            <div data-testid="under" :class="UNDER" />
            <Glass>
              <Button class="px-4 text-xs font-normal"><span><Spinner class="mr-1 inline align-text-bottom" />A line on its way</span></Button>
            </Glass>
          </div>
          <p class="text-xs text-muted-foreground">a spinner before its words</p>
        </div>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">glass pane</h2>
      <div data-testid="kit-glass-pane" class="flex flex-col gap-2 p-2">
        <div class="relative px-4 py-3">
          <div data-testid="under" :class="UNDER" />
          <GlassPane class="flex flex-col rounded-composer">
            <textarea rows="1" aria-label="An empty field" placeholder="A placeholder" :class="FIELD" />
            <textarea rows="1" aria-label="A field with words" value="Words that were written" :class="FIELD" />
            <div class="flex items-center p-1">
              <Button size="round" variant="glass" aria-label="Add"><PlusIcon class="size-mark" /></Button>
              <Button size="round" variant="glass" aria-label="Update, held" aria-disabled="true"><RotateCwIcon class="size-mark" /></Button>
              <span class="px-3 text-sm text-glass-quiet">Quiet words</span>
              <Button size="round" aria-label="Send" class="ml-auto"><ArrowUpIcon class="size-mark" /></Button>
            </div>
          </GlassPane>
        </div>
        <p class="text-xs text-muted-foreground">a field that is empty and one with words, two bare controls, one of them held, quiet words, and one control that fills itself</p>
      </div>
    </section>

    <section class="flex flex-col gap-3">
      <h2 class="text-xl font-semibold">scroll edge</h2>
      <div v-for="{ state, edge, at } in EDGES" :key="state" :data-testid="`kit-${state}`" class="flex flex-col gap-2 p-2">
        <div class="relative h-32 overflow-hidden rounded-card bg-user-tile">
          <p data-testid="passing" class="max-w-panel px-4 text-base/6 text-user-tile-foreground">
            Words that pass beneath the edge of a view, of as many lines as fill it from its first point to its last and past it, so that a line of them lies at every height as they are moved, and each is seen whole below the foot of the edge and evenly less the higher it stands above it, down to nothing, on a phone as on a wide screen, for as many lines as there are.
          </p>
          <div data-testid="edge" :class="['absolute inset-x-0 isolate h-16', at]"><ScrollEdge :edge="edge" /></div>
        </div>
        <p class="text-xs text-muted-foreground">over lines of words, the {{ edge }} one</p>
      </div>
    </section>
  </div>
</template>
