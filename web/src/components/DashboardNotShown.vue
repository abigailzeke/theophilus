<script setup lang="ts">
// DashboardNotShown: the panels that the dashboard does not show, under its
// tiles while it is arranged: under a heading for each kind of tool, in the
// order the registry has them, with what is the server's own under
// Theophilus's, and last, under one of their own, tools of a kind that this
// App does not know. Each group is in the order of its titles, and one of
// many is closed to its heading at first. A press on one says `show`. Over them
// stands what hiding a panel does to what the `agent` asks, which is so of every
// panel, whichever of these it is of.
import { PlusIcon } from '@lucide/vue'
import { computed } from 'vue'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import type { HeldPanel } from '../lib/dashboard'
import { KINDS, type Kind } from '../lib/panel-mark'
import { W } from '../lib/words'

const props = defineProps<{ panels: readonly HeldPanel[]; agent: string }>()
const emit = defineEmits<{ show: [id: string] }>()

const D = W.dashboard
// Twelve are some five rows, a third of a phone.
const CLOSES_PAST = 12

type Group = Kind | 'other'
const groupOf = ({ tool, kind }: HeldPanel): Group => (tool === null ? 'own' : (kind ?? 'other'))
const groups = computed(() => {
  const inTurn = [...props.panels].sort((one, other) => one.title.localeCompare(other.title))
  return [...KINDS, 'other' as const].map((group) => ({ group, panels: inTurn.filter((panel) => groupOf(panel) === group) })).filter(({ panels }) => panels.length)
})
</script>

<template>
  <section data-testid="not-shown" :aria-label="D.notShown">
    <h2 class="px-1 font-heading text-xl font-semibold">{{ D.notShown }}</h2>
    <p class="mt-1 px-1 text-sm text-muted-foreground">{{ D.whileHidden(agent) }}</p>
    <Collapsible v-for="{ group, panels: away } in groups" :key="group" data-testid="not-shown-group" :default-open="away.length <= CLOSES_PAST" class="mt-2">
      <h3 class="px-1"><CollapsibleTrigger class="w-full text-sm font-medium">{{ D.kinds[group] }} <span class="mr-auto font-normal text-muted-foreground tabular-nums">{{ away.length }}</span></CollapsibleTrigger></h3>
      <CollapsibleContent>
        <ul role="list" class="flex flex-wrap gap-2 pb-2">
          <li v-for="panel in away" :key="panel.id" class="min-w-0"><Button :data-panel="panel.id" variant="ghost" type="button" class="max-w-full gap-1.5 bg-agent-tile pr-4 pl-3" :aria-label="D.show(panel.title)" :aria-disabled="panel.saving ? 'true' : undefined" @click="emit('show', panel.id)"><PlusIcon /><bdi class="truncate">{{ panel.title }}</bdi></Button></li>
        </ul>
      </CollapsibleContent>
    </Collapsible>
  </section>
</template>
