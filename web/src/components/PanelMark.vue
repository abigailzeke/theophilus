<script setup lang="ts">
// PanelMark: what a panel of the dashboard is about, its mark
// (lib/panel-mark.ts), as an icon: never a product's, and for the App's own
// memory the App's own arch. ICONS has a row for each mark, and is the one
// place that knows one mark from another. It is decoration: the panel's
// title says what it is about. At the small icon's size and in the colour
// of the words beside it, unless the caller's class gives others.
import { BlocksIcon, CalendarIcon, FolderIcon, GaugeIcon, LayersIcon, ListChecksIcon, MailIcon } from '@lucide/vue'
import type { Component, HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import type { Mark } from '../lib/panel-mark'
import AppSeal from './AppSeal.vue'

const props = defineProps<{ mark: Mark; class?: HTMLAttributes['class'] }>()

const ICONS: Record<Mark, Component> = {
  queue: ListChecksIcon,
  memory: AppSeal,
  usage: GaugeIcon,
  context: LayersIcon,
  files: FolderIcon,
  calendar: CalendarIcon,
  mail: MailIcon,
  tool: BlocksIcon,
}
</script>

<template>
  <component :is="ICONS[mark]" data-testid="panel-mark" :data-mark="mark" :class="cn('size-icon-sm shrink-0 text-current', props.class)" aria-hidden="true" />
</template>
