<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { useId, useTemplateRef } from 'vue'
import { Card } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import Collapsible from './Collapsible.vue'
import CollapsibleChevron from './CollapsibleChevron.vue'
import CollapsibleContent from './CollapsibleContent.vue'
import CollapsibleTrigger from './CollapsibleTrigger.vue'

// A section of a page that opens and closes: a card whose heading is the
// button that opens it, with a line under the heading that says what the
// section holds, both always shown. The button is named by the heading's
// words and described by the line, and the whole head presses it. What the
// section holds, the default slot, is a card's groups. It is kept while it
// is closed, so that nothing typed in it is lost, and the browser's own
// search finds it there and opens it, where the browser can.
const props = withDefaults(defineProps<{
  // The heading's level, by where the section stands on its page.
  heading?: 'h2' | 'h3' | 'h4'
  // The id of the heading's button.
  titleId?: string
  class?: HTMLAttributes['class']
}>(), {
  heading: 'h2',
  titleId: () => useId(),
})
const open = defineModel<boolean>('open', { default: false })

// A press that closes the section leaves the focus on its head, in a browser
// too where a press moves no focus, as Safari's does not: with the focus in
// what is closed, it would be lost. The keyboard's focus is there already,
// so the focus moved here is a pointer's, and draws no ring.
const head = useTemplateRef<HTMLButtonElement>('head')
function pressed(opens: boolean) {
  if (!opens && document.activeElement !== head.value) head.value?.focus({ preventScroll: true, focusVisible: false })
}
</script>

<template>
  <Collapsible v-model:open="open" as-child :unmount-on-hide="false" @update:open="pressed">
    <Card as="section" :aria-labelledby="titleId" :class="cn('divide-y-0', props.class)">
      <div data-slot="collapsible-section-head" class="relative px-4 pt-1.5 pb-3.5 md:px-6">
        <component :is="heading" class="font-heading text-xl font-semibold">
          <CollapsibleTrigger as-child>
            <button
              :id="titleId"
              ref="head"
              type="button"
              :aria-describedby="`${titleId}-says`"
              class="flex min-h-target w-full items-center justify-between gap-3 text-left outline-none after:absolute after:inset-0 after:rounded-card after:transition-colors hover:after:bg-accent focus-visible:after:outline-3 focus-visible:after:outline-offset-2 focus-visible:after:outline-ring active:after:bg-pressed data-open:after:rounded-b-none motion-reduce:after:transition-none"
            >
              <slot name="title" />
              <CollapsibleChevron class="size-icon text-muted-foreground" />
            </button>
          </CollapsibleTrigger>
        </component>
        <p :id="`${titleId}-says`" data-slot="collapsible-section-says" class="-mt-1.5 pr-8 text-sm text-muted-foreground wrap-anywhere"><slot name="says" /></p>
      </div>
      <CollapsibleContent class="overflow-clip motion-safe:data-closed:animate-collapsible-up motion-safe:data-open:animate-collapsible-down">
        <div class="flex flex-col divide-y divide-border-subtle border-t border-border-subtle">
          <slot />
        </div>
      </CollapsibleContent>
    </Card>
  </Collapsible>
</template>
