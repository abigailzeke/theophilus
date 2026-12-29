<script setup lang="ts">
// PanelMark: what a panel of the dashboard is about, its mark
// (lib/panel-mark.ts), as an icon: never a product's, and for the App's own
// memory the App's own arch. ICONS has a row for each mark, and is the one
// place that knows one mark from another; and OF_KIND one for each kind of
// tool, so that forty tools are told apart by where they come from. It is
// decoration: the panel's title says what it is about. At the small icon's
// size and in the colour of the words beside it, unless the caller's class
// gives others.
//
// A panel's own `icon`, where it has one, stands in its mark's place, as the mask
// of one element: of what its file holds the shape alone is used, in the colour
// that the mark would have, and none of it is markup of the page. That colour is
// its ground, which a browser that puts the user's own colours in place of a page's
// makes the page's own, so there it is their colour for text by name. Where the
// browser cannot draw it, which a mask does not say, the mark stands.
import { BlocksIcon, BotIcon, CalendarIcon, FolderIcon, GaugeIcon, LayersIcon, ListChecksIcon, MailIcon, PackageIcon, PlugIcon, ServerIcon, SquareTerminalIcon } from '@lucide/vue'
import { shallowRef, watch, type Component, type HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import type { Kind, Mark } from '../lib/panel-mark'
import AppSeal from './AppSeal.vue'

const props = defineProps<{ mark: Mark; kind?: Kind | null; icon?: string | null; class?: HTMLAttributes['class'] }>()

const ICONS: Record<Mark, Component> = {
  queue: ListChecksIcon,
  memory: AppSeal,
  usage: GaugeIcon,
  context: LayersIcon,
  files: FolderIcon,
  calendar: CalendarIcon,
  mail: MailIcon,
  subagents: BotIcon,
  tool: BlocksIcon,
}
const OF_KIND: Record<Kind, Component> = { 'module': PackageIcon, 'account': PlugIcon, 'connection': ServerIcon, 'built-in': SquareTerminalIcon, 'own': AppSeal }

// The icon that could not be drawn, by its address.
const lost = shallowRef<string | null>(null)
watch(() => props.icon, (icon) => {
  if (!icon) return
  const image = new Image()
  image.onerror = () => void (lost.value = icon)
  image.src = icon
}, { immediate: true })
</script>

<template>
  <span v-if="icon && icon !== lost" data-testid="panel-mark" data-mark="icon" :style="{ '--icon': `url(${icon})` }" :class="cn('inline-block size-icon-sm shrink-0 bg-current forced-colors:bg-[CanvasText] mask-(--icon) mask-contain mask-center mask-no-repeat', props.class)" aria-hidden="true" />
  <component v-else :is="mark === 'tool' && kind ? OF_KIND[kind] : ICONS[mark]" data-testid="panel-mark" :data-mark="mark" :class="cn('size-icon-sm shrink-0 text-current', props.class)" aria-hidden="true" />
</template>
