<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockQuestion } from '.'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemLink, ItemTitle } from '@/components/ui/item'
import { Picture } from '@/components/ui/picture'
import { BLOCK_ASKS } from '.'

// Questions, in the order they were asked, each a row the card's width,
// split by the hairlines of the kit's list: at its start the mark of what
// it asks for, which a screen reader hears in words; the question, whole
// however long it is; under it whose suggestion follows, that suggestion
// in the text's colour, and why; or, with a reason and no suggestion,
// whose that is, and the reason; and on a line of its own the name of the
// file it is about. The file's picture stands small at the row's end. The
// rows are to be read, and nothing in one can be pressed: after all it
// holds, a row keeps the room of a small icon, for the mark of one that
// can. Each is placed, so that the words for a screen reader, which are
// laid out apart, lengthen no page that a list of them scrolls in.
const props = defineProps<{
  items: readonly BlockQuestion[]
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <ItemGroup
    as="ol"
    data-slot="block-questions"
    :class="props.class"
  >
    <Item
      v-for="item in items"
      :key="item.number"
      class="relative py-0"
    >
      <ItemLink as="div" class="items-start px-4 py-3">
        <component :is="BLOCK_ASKS[item.asks]" data-slot="block-asks" aria-hidden="true" class="size-icon shrink-0 text-muted-foreground" />
        <ItemContent class="gap-0.5">
          <span class="sr-only">{{ item.says }}</span>
          <ItemTitle class="text-control">
            <bdi>{{ item.question }}</bdi>
          </ItemTitle>
          <ItemDescription v-if="item.suggestion" class="text-pretty">
            {{ item.suggestion.by }} <bdi class="text-foreground">{{ item.suggestion.words }}</bdi>{{ item.suggestion.stop }} <bdi v-if="item.suggestion.why">{{ item.suggestion.why }}</bdi>
          </ItemDescription>
          <ItemDescription v-else-if="item.reason" class="text-pretty">
            {{ item.reason.by }} <bdi>{{ item.reason.words }}</bdi>
          </ItemDescription>
          <ItemDescription v-if="item.file">
            <bdi>{{ item.file }}</bdi>
          </ItemDescription>
        </ItemContent>
        <Picture v-if="item.picture" :src="item.picture" :of="items" class="size-10 shrink-0 rounded-sm" />
        <span data-slot="block-room" aria-hidden="true" class="size-icon-sm shrink-0" />
      </ItemLink>
    </Item>
  </ItemGroup>
</template>
