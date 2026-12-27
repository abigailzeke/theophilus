<script setup lang="ts" generic="T extends BlockItem">
import type { ComponentPublicInstance, HTMLAttributes } from 'vue'
import type { BlockItem } from '.'
import { ChevronRightIcon } from '@lucide/vue'
import { computed } from 'vue'
import { FieldError } from '@/components/ui/field'
import { Item, ItemContent, ItemDescription, ItemLink, ItemText, ItemTitle } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'
import { BLOCK_TONES, firstLines, ROW_SHADE, UNDER } from '.'
import BlockRows from './BlockRows.vue'
import { useUnread } from './open-part'

// A list, each item a row the card's width, split by hairlines: its title,
// and under it its note and its facts, where it has them. An item's picture
// stands small at its row's start, or its icon in a square as large, and so does
// the mark of how it stands, whose words are in its facts; where any row has a
// mark, one with none keeps its room, so that their titles start on one line. A
// long list may be shown in part, by `most` and `rest` (BlockRows.vue). A row is
// known by its item's key, which its words carry as data-key for whoever looks
// for them, so that what has the focus, or a press that has begun, is on the
// same item as another comes above it; and by its place where its item has none,
// or two have the same.
//
// - One with an address, `href`, is a link as wide as its row, in a tab of its
//   own, with an arrow at its end. The list says that it was pressed, by `open`,
//   with the event, which may be stopped, and the item; and by `ready` that a
//   pointer came down on it. What a press does is its caller's. Where the place
//   it stands in covers some of it, it takes a press while some of its words can
//   be read (open-part.ts).
// - One that is `lost` leads nowhere: its title is in grey, and its icon in a
//   dashed square. Its facts say why.
// - Any other is there to be read, in the same place.
// - A sentence of an item's own, `error`, stands under its row.
//
// `short` is for a place that shows a few at a glance, in rows of one height:
// an item's title in as many lines as its row has room for, and under it one
// line alone, its note, or its facts where it has none; and facts that a note
// stands in place of are heard still.
const props = defineProps<{
  items: readonly T[]
  most?: number
  rest?: string
  short?: boolean
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ open: [event: MouseEvent, item: T], ready: [item: T], more: [] }>()

// Whether any of the rows shown has a mark.
const isMarked = computed(() => props.items.slice(0, props.most).some(({ tone }) => tone))
const keyOf = ({ key }: T, index: number) => (key && props.items.filter((each) => each.key === key).length === 1 ? key : index)

const { isUnread, hold } = useUnread<string | number>()
// By the key that a row was drawn by, since one that leaves the list has none to
// be found by there any more.
const holding = (key: string | number) => (row: unknown) => hold(key, (row as ComponentPublicInstance | null)?.$el ?? null)
const leads = (item: T) => Boolean(item.href) && !item.lost
const linkOf = (item: T) => ({ href: item.href!, target: '_blank', rel: 'noopener noreferrer', onPointerdown: () => emit('ready', item), onClick: (event: MouseEvent) => emit('open', event, item) })

// The square that an item's picture or its icon stands in.
const SQUARE = 'shrink-0 rounded-sm'
const sizeOf = (isShort: boolean) => (isShort ? 'size-[min(--spacing(10),100cqh)]' : 'size-10')
</script>

<template>
  <BlockRows
    v-slot="{ item, index }"
    data-slot="block-list"
    :items="items"
    :key-of="keyOf"
    :most="most"
    :rest="rest"
    :short="short"
    :class="props.class"
    @more="emit('more')"
  >
    <Item :data-state="item.lost ? 'lost' : undefined" class="relative gap-y-0 py-0">
      <ItemLink
        :ref="holding(keyOf(item, index))"
        :as="leads(item) ? 'a' : 'div'"
        :data-key="item.key ?? undefined"
        v-bind="leads(item) ? linkOf(item) : {}"
        :class="[!short && 'py-3', leads(item) && ['relative rounded-none after:-inset-x-2.5', ROW_SHADE, isUnread(keyOf(item, index)) && 'pointer-events-none']]"
      >
        <Picture v-if="item.picture" :src="item.picture" :of="items" :class="[SQUARE, sizeOf(short)]" />
        <span v-else-if="item.icon" data-slot="block-icon" aria-hidden="true" class="grid place-items-center text-muted-foreground" :class="[SQUARE, sizeOf(short), item.lost ? 'border border-dashed border-input' : 'bg-foreground/8']"><component :is="item.icon" class="size-icon" /></span>
        <component :is="BLOCK_TONES[item.tone].icon" v-if="item.tone" data-slot="block-tone" aria-hidden="true" class="size-icon-sm shrink-0" :class="[BLOCK_TONES[item.tone].ink, !short && 'mt-0.5 self-start']" />
        <span v-else-if="isMarked" class="w-icon-sm shrink-0" />
        <ItemContent :class="short ? 'gap-0' : 'gap-0.5'">
          <ItemTitle :class="['text-control', short && 'w-full', item.lost && 'font-medium text-muted-foreground']">
            <bdi :class="short && firstLines(Boolean(item.note || item.facts))">{{ item.title }}</bdi>
          </ItemTitle>
          <ItemText v-if="item.note" :class="['flex-none', short && ['w-full truncate text-muted-foreground', UNDER]]">
            <bdi>{{ item.note }}</bdi>
          </ItemText>
          <ItemDescription v-if="item.facts" :class="['tabular-nums', short && (item.note ? 'sr-only' : ['w-full truncate', UNDER])]">
            <bdi>{{ item.facts }}</bdi>
          </ItemDescription>
        </ItemContent>
        <span v-if="leads(item)" data-slot="block-arrow" class="grid w-6 shrink-0 place-items-center text-muted-foreground"><ChevronRightIcon class="size-icon" aria-hidden="true" /></span>
      </ItemLink>
      <FieldError v-if="item.error" class="basis-full pb-3 wrap-anywhere">{{ item.error }}</FieldError>
    </Item>
  </BlockRows>
</template>
