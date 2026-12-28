<script setup lang="ts">
// DashboardArrange: the bar that acts on the panel picked while the page is
// arranged: its mark and title, what hides it, what moves it first, earlier
// or later, and its three sizes. Every panel is acted on alike, and what is
// asked for is said, one thing at a time, and done by whoever holds the page.
// Where it stands is the page's (DashboardPage.vue).
//
// `orders` gives the order that each move would ask for, or null where it
// would ask for none, whose control is then shown as off and keeps the focus.
// Where nothing is picked, the bar's place says how a panel is.
//
// By the keyboard, the arrows go along the bar, and Escape says `leave`.
//
// In a bar that is narrow for its text the title keeps the room of the marks
// beside it, and the marks on its round controls never outgrow those.
import { ArrowLeftIcon, ArrowLeftToLineIcon, ArrowRightIcon, EyeOffIcon, RectangleHorizontalIcon, RectangleVerticalIcon, SquareIcon } from '@lucide/vue'
import { useTemplateRef, type Component } from 'vue'
import { Glass } from '@/components/ui/glass'
import { Toolbar, ToolbarButton, ToolbarSeparator, ToolbarToggleGroup, ToolbarToggleItem } from '@/components/ui/toolbar'
import { MOVES, type Move } from '../lib/arrange'
import { PANEL_SIZES, type HeldPanel, type PanelSize } from '../lib/dashboard'
import { W } from '../lib/words'
import PanelMark from './PanelMark.vue'

defineProps<{ panel: HeldPanel | null; orders: Readonly<Record<Move, readonly string[] | null>> }>()
const emit = defineEmits<{ arrange: [order: readonly string[]]; size: [size: PanelSize]; hide: []; leave: [] }>()

const D = W.dashboard
const ARROWS: Record<Move, Component> = { first: ArrowLeftToLineIcon, earlier: ArrowLeftIcon, later: ArrowRightIcon }
const SHAPES: Record<PanelSize, Component> = { small: SquareIcon, wide: RectangleHorizontalIcon, tall: RectangleVerticalIcon }

const MARK = 'size-[min(--spacing(5),24px)]'

// The control that takes the focus as the bar is gone to: the first that moves
// the panel, or, where none does, as for one that is alone, the first of any.
const moves = useTemplateRef<HTMLElement>('moves')
const FREE = 'button:not([aria-disabled=true])'
const control = () => moves.value?.querySelector<HTMLElement>(FREE) ?? moves.value?.closest('[role=toolbar]')?.querySelector<HTMLElement>(FREE) ?? null
defineExpose({ control })
</script>

<template>
  <Glass v-if="panel" data-testid="arrange-bar" class="w-full rounded-panel p-1.5">
    <Toolbar class="@container flex-1" :aria-label="panel.title" @keydown.esc.stop.prevent="emit('leave')">
      <div class="flex items-center gap-2 pl-2.5">
        <PanelMark :mark="panel.mark" :kind="panel.kind" :icon="panel.icon" class="@max-[17rem]:hidden" />
        <p class="min-w-0 flex-1 truncate text-sm font-semibold"><bdi>{{ panel.title }}</bdi></p>
        <ToolbarButton data-testid="arrange-hide" class="gap-1.5 px-3.5 text-sm" :aria-disabled="panel.saving ? 'true' : undefined" @click="emit('hide')"><EyeOffIcon class="@max-[17rem]:hidden" />{{ D.hide }}</ToolbarButton>
      </div>
      <div class="flex items-center justify-between">
        <div ref="moves" class="flex">
          <ToolbarButton v-for="move in MOVES" :key="move" :data-testid="`arrange-${move}`" size="round" :aria-label="D.moves[move]" :aria-disabled="orders[move] ? undefined : 'true'" @click="emit('arrange', orders[move]!)"><component :is="ARROWS[move]" :class="MARK" /></ToolbarButton>
        </div>
        <ToolbarSeparator />
        <ToolbarToggleGroup :model-value="panel.size" :aria-label="D.size" @update:model-value="(size) => emit('size', size)">
          <ToolbarToggleItem v-for="size in PANEL_SIZES" :key="size" :data-testid="`arrange-${size}`" :value="size" :aria-label="D.sizes[size]"><component :is="SHAPES[size]" :class="MARK" /></ToolbarToggleItem>
        </ToolbarToggleGroup>
      </div>
    </Toolbar>
  </Glass>
  <Glass v-else data-testid="arrange-hint" class="mx-auto px-5 py-2 text-sm"><p><span class="pointer-coarse:hidden">{{ D.pick }}</span><span class="hidden pointer-coarse:inline">{{ D.pickByTouch }}</span></p></Glass>
</template>
