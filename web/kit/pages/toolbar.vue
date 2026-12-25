<script setup lang="ts">
// The kit's toolbar, on a Glass and by itself, each state in an element named
// kit-toolbar-<state>: controls that act, one of them held, a line, and a few
// of which one is on. What was pressed is said under each. Its words are
// placeholders. e2e/kit/toolbar.mjs drives it.
import { ArrowLeftIcon, ArrowRightIcon, RectangleHorizontalIcon, RectangleVerticalIcon, SquareIcon } from '@lucide/vue'
import { reactive } from 'vue'
import { Glass } from '@/components/ui/glass'
import { Toolbar, ToolbarButton, ToolbarSeparator, ToolbarToggleGroup, ToolbarToggleItem } from '@/components/ui/toolbar'

const SHAPES = { one: SquareIcon, two: RectangleHorizontalIcon, three: RectangleVerticalIcon }
const bars = reactive({ glass: { on: 'one' as keyof typeof SHAPES, said: [] as string[] }, plain: { on: 'two' as keyof typeof SHAPES, said: [] as string[] } })
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-10 px-4 py-8">
    <h2 class="text-xl font-semibold">toolbar</h2>
    <div v-for="(bar, name) in bars" :key="name" :data-testid="`kit-toolbar-${name}`" class="flex flex-col gap-2 p-2">
      <component :is="name === 'glass' ? Glass : 'div'" :class="name === 'glass' && 'rounded-panel p-1.5'">
        <Toolbar :aria-label="`A thing, ${name}`" class="flex flex-wrap items-center gap-x-1">
          <ToolbarButton variant="ghost" class="px-3.5 text-sm" @click="bar.said.push('words')">Words</ToolbarButton>
          <ToolbarButton variant="outline" size="round" aria-label="Back" aria-disabled="true" @click="bar.said.push('back')"><ArrowLeftIcon /></ToolbarButton>
          <ToolbarButton variant="outline" size="round" aria-label="On" @click="bar.said.push('on')"><ArrowRightIcon /></ToolbarButton>
          <ToolbarSeparator class="mx-1" />
          <ToolbarToggleGroup :model-value="bar.on" aria-label="Shape" @update:model-value="(on) => (bar.said.push(on), (bar.on = on))">
            <ToolbarToggleItem v-for="(icon, shape) in SHAPES" :key="shape" :value="shape" :aria-label="`Shape ${shape}`"><component :is="icon" /></ToolbarToggleItem>
          </ToolbarToggleGroup>
        </Toolbar>
      </component>
      <p data-testid="said" class="text-xs text-muted-foreground">Said: {{ bar.said.join(' ') || 'nothing' }}</p>
    </div>
  </div>
</template>
