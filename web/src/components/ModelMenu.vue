<script setup lang="ts">
// ModelMenu: the conversation's model, named in a quiet pill that opens a
// menu of the models above `reference`, the card the pill stands in, with
// its left edge on the card's, so the words in the card stay in view; or
// above the pill itself when no reference is given. The models are radio
// items in a group named by the menu's label, the chosen one checked; a
// model's line, such as Fable's about billing, sits under its name and
// describes it; the foot says when a choice takes effect, and describes
// the menu. Choosing emits the model's menu value; the menu shows the
// choice once `chosen` says so. A class its caller gives goes to the pill,
// as the kit's parts take theirs.
import type { HTMLAttributes } from 'vue'
import { ChevronDownIcon } from '@lucide/vue'
import { useId } from 'vue'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import type { MenuChoice } from '../lib/models'
import { W } from '../lib/words'

const props = defineProps<{ model: string; choices: MenuChoice[]; chosen: string; reference?: HTMLElement | null; class?: HTMLAttributes['class'] }>()
const emit = defineEmits<{ choose: [value: string] }>()

const id = useId()
const footId = `${id}-foot`
const lineId = (index: number) => `${id}-line-${index}`

function choose(value: unknown) {
  if (typeof value === 'string') emit('choose', value)
}
</script>

<template>
  <DropdownMenu>
    <DropdownMenuTrigger as-child>
      <Button
        variant="ghost"
        data-testid="model-menu-trigger"
        :class="cn('h-auto min-h-target max-w-full min-w-0 shrink gap-1 pr-2 pl-3 text-sm text-muted-foreground aria-expanded:bg-accent aria-expanded:text-foreground', props.class)"
      >
        <span class="sr-only">{{ W.top.model }}: </span>
        <bdi class="truncate">{{ props.model }}</bdi>
        <ChevronDownIcon :stroke-width="1.75" />
      </Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent side="top" align="start" :side-offset="8" :reference="props.reference ?? undefined" :aria-describedby="footId" class="w-70">
      <DropdownMenuRadioGroup :model-value="props.chosen" @update:model-value="choose">
        <DropdownMenuLabel>{{ W.top.model }}</DropdownMenuLabel>
        <DropdownMenuRadioItem
          v-for="(choice, index) in props.choices"
          :key="choice.value"
          :value="choice.value"
          :aria-describedby="choice.line ? lineId(index) : undefined"
        >
          <span class="flex min-w-0 flex-col">
            <bdi class="font-medium">{{ choice.label }}</bdi>
            <span v-if="choice.line" :id="lineId(index)" class="text-xs text-muted-foreground" aria-hidden="true">{{ choice.line }}</span>
          </span>
        </DropdownMenuRadioItem>
      </DropdownMenuRadioGroup>
      <DropdownMenuSeparator />
      <p :id="footId" class="px-3 pt-1 pb-1 text-xs text-muted-foreground">{{ W.composer.takesEffect }}</p>
    </DropdownMenuContent>
  </DropdownMenu>
</template>
