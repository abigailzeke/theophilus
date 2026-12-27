<script setup lang="ts">
// DashboardTop: what the dashboard's top holds, in one row: the way back, a
// circle with the arrow alone; the page's name, its one heading; and, where
// arranging is offered (`arranges`), Edit, or Done while the page is arranged.
// It is that and nothing round it: where a top stands, its padding, its
// height and the ground that what passes beneath fades into are the frame's
// (App.vue).
//
// The name is never cut. It takes no row of its own from the tiles, but where the
// top is too narrow for its text: there it stands in the middle under the
// controls. That goes by the most there is to hold, "Edit dashboard" beside Done
// with its spinner, whatever is held, so that the top is as high in either mode
// and no tile moves as arranging begins. The name is there while the page
// stands at its beginning, and gives way to the eye as the tiles pass beneath
// (`passing`), since it has no glass to be read on; a screen reader finds it
// always. Edit and Done are one control in one place, so that the focus stays
// on it as its name changes; it takes the focus too where that was on the way
// back, which is away while the page is arranged. As it changes its first moments
// begin (ui/first-moments), in which it takes no press, by a key either, so that
// a double one on either does not undo itself. While a change is being saved
// (`saving`) Done has a spinner.
import { ChevronLeftIcon } from '@lucide/vue'
import { useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { useFirstMoments } from '@/components/ui/first-moments'
import { Glass } from '@/components/ui/glass'
import { Spinner } from '@/components/ui/spinner'
import { useKeptFocus } from '../lib/kept-focus'
import { W } from '../lib/words'

const props = defineProps<{ arranges?: boolean; arranging?: boolean; saving?: boolean; passing?: boolean }>()
const emit = defineEmits<{ back: []; edit: []; done: [] }>()

const { begin, guard } = useFirstMoments({ keys: true })
watch(() => props.arranging, begin, { flush: 'sync' })

const row = useTemplateRef<HTMLElement>('row')
const side = useTemplateRef<HTMLElement>('side')
useKeptFocus(row, () => () => side.value?.querySelector('button'))
</script>

<template>
  <div ref="row" data-testid="dashboard-top" class="@container relative flex flex-wrap items-center gap-x-2">
    <div class="flex-1 basis-0">
      <Glass v-if="!arranging"><Button data-testid="dashboard-back" size="round" :aria-label="W.dashboard.back" @click="emit('back')"><ChevronLeftIcon /></Button></Glass>
    </div>
    <h1 data-testid="dashboard-title" tabindex="-1" :class="['font-heading text-base font-semibold transition-opacity duration-fast motion-reduce:transition-none @max-[14.25rem]:order-last @max-[14.25rem]:basis-full @max-[14.25rem]:text-center', passing && 'opacity-0']">{{ arranging ? W.dashboard.editNamed : W.dashboard.title }}</h1>
    <div ref="side" class="flex flex-1 basis-0 justify-end">
      <Glass v-if="arranges" class="shrink-0">
        <Button v-bind="guard" data-testid="dashboard-edit" class="px-4.5 text-base font-semibold max-[22rem]:px-3" :aria-label="arranging ? undefined : W.dashboard.editNamed" @click="arranging ? emit('done') : emit('edit')"><Spinner v-if="arranging && saving" />{{ arranging ? W.dashboard.done : W.dashboard.edit }}</Button>
      </Glass>
    </div>
    <p class="sr-only" role="status">{{ saving ? W.dashboard.saving : '' }}</p>
  </div>
</template>
