<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockScheduled, BlockScheduleGroup } from '.'
import { nextTick, useTemplateRef, watch } from 'vue'
import { Badge } from '@/components/ui/badge'
import { Item, ItemGroup } from '@/components/ui/item'
import { glideAll } from '@/lib/motion'
import { cn } from '@/lib/utils'
import { BLOCK_TONES } from '.'
import BlockMore from './BlockMore.vue'

// The things of a day in order, each a row of three places: when it is, what it
// is, and how it stands, a tick for one that is done and a word for one that is
// under way. So when they are is one column, which is read down, and one with no
// when leaves no place empty for it. The day is named over them all, by `title`,
// and each group by its own. Nothing in it is a control but the last row of one
// that is shown in part, and it knows no clock: whatever is said of now, its
// caller says.
//
// A row is known by its thing's number. One that takes another place among the
// others glides there, in the time of the row's own classes, and stands there at
// once for a reader who asked for less motion.
//
// `short` is for a place that shows a few at a glance and has a height of its
// own: rows of one line and one height, with no hairline, under no title, from
// the top down, and lower where that place has not the room for them; when one
// ends is heard there and not drawn. `rest` says what is left out: in short on a
// row that is a control (BlockMore.vue), which says by `more` that it was
// pressed, and otherwise as a line of words.
//
// Where the place is narrow for its text, when a thing is stands over its title:
// in short by `stacked`, since a row is then twice as high, and whoever says how
// many there are has to know; and otherwise by the block's own width.
//
// A title begins at its column's start whichever way it is written, and goes on in
// its own direction, so that one with no room for all of it is cut at its end. It
// is no bdi in there, since what stands in one says nothing of that direction.
const props = defineProps<{
  title?: string
  groups: readonly BlockScheduleGroup[]
  short?: boolean
  stacked?: boolean
  rest?: string
  class?: HTMLAttributes['class']
}>()
const emit = defineEmits<{ more: [] }>()

const [BESIDE, OVER] = ['grid-cols-[--spacing(12)_minmax(0,1fr)_auto]', 'grid-cols-[minmax(0,1fr)_auto]']
const columnsOf = ({ when }: BlockScheduled) => (when === null || props.stacked ? OVER : props.short ? BESIDE : [BESIDE, '@max-[14rem]:grid-cols-[minmax(0,1fr)_auto]'])
const TITLES = { done: 'text-muted-foreground', now: 'font-semibold', none: 'font-medium' }

// The rows that are to stand in another place among the others, each by its
// element, measured before they are drawn there.
const root = useTemplateRef<HTMLElement>('root')
const numbersOf = (groups: readonly BlockScheduleGroup[]) => groups.flatMap(({ items }) => items.map(({ number }) => number))
watch(() => numbersOf(props.groups), (numbers, before) => {
  const rows = root.value!.querySelectorAll<HTMLElement>('[data-slot=block-scheduled]')
  void glideAll([...rows].filter((_, at) => numbers.includes(before[at]!) && numbers.indexOf(before[at]!) !== at), nextTick)
})
</script>

<template>
  <div ref="root" data-slot="block-schedule" :class="cn('@container flex flex-auto flex-col px-4', short ? 'min-h-0' : 'pt-3', props.class)">
    <div v-for="(group, index) in groups" :key="index" :class="short ? 'flex min-h-0 flex-1 flex-col' : index > 0 && 'pt-5'">
      <h3 v-if="title && index === 0" class="pb-1 text-sm font-medium text-muted-foreground wrap-anywhere">
        {{ title }}
      </h3>
      <h4 v-if="group.title" class="pb-1 text-sm font-medium text-muted-foreground wrap-anywhere">
        <bdi>{{ group.title }}</bdi>
      </h4>
      <ItemGroup as="ol" :class="short && 'min-h-0 flex-1 divide-y-0'">
        <Item
          v-for="item in group.items"
          :key="item.number"
          data-slot="block-scheduled"
          :data-stands="item.stands ?? undefined"
          :class="[
            'grid items-baseline gap-x-3 gap-y-0 transition-none duration-base ease-standard',
            columnsOf(item),
            short ? ['min-h-0 flex-1 content-center py-0', stacked ? 'max-h-19' : 'max-h-9.5'] : 'min-h-target py-2.5',
          ]"
        >
          <span v-if="item.spoken" class="sr-only">{{ item.spoken }}</span>
          <div v-if="item.when !== null" data-slot="block-when" aria-hidden="true" :class="['whitespace-nowrap tabular-nums', stacked ? 'col-span-full text-xs' : 'text-sm', short ? 'text-muted-foreground' : '@max-[14rem]:col-span-full']">
            {{ item.when }}
            <div v-if="item.until && !short" data-slot="block-until" class="text-xs text-muted-foreground">
              {{ item.until }}
            </div>
          </div>
          <div data-slot="block-what" dir="auto" :class="['min-w-0 text-left text-control', short ? 'truncate' : 'wrap-anywhere', TITLES[item.stands ?? 'none']]">
            {{ item.title }}
          </div>
          <div v-if="item.stands" data-slot="block-stands" class="flex h-5 items-center self-start">
            <Badge v-if="item.stands === 'now'" variant="current">
              {{ item.says }}
            </Badge>
            <template v-else>
              <component :is="BLOCK_TONES.good.icon" class="size-icon-sm" :class="BLOCK_TONES.good.ink" aria-hidden="true" /><span class="sr-only">{{ item.says }}</span>
            </template>
          </div>
        </Item>
      </ItemGroup>
    </div>
    <template v-if="rest">
      <BlockMore v-if="short" @click="emit('more')">
        {{ rest }}
      </BlockMore>
      <p v-else data-slot="block-rest" class="py-3 text-sm text-muted-foreground">
        {{ rest }}
      </p>
    </template>
  </div>
</template>
