<script setup lang="ts">
// PanelPicture: the picture that leads a panel of the dashboard, cut to
// fill the place its caller gives it, on a ground that keeps that place
// before it comes. Where it cannot be loaded a file's icon stands there,
// until the panel is read again, `read` being when it last was. It is
// decoration: the file's name stands beside it.
import { FileTextIcon } from '@lucide/vue'
import { ref, watch, type HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ picture: string; read: Date | null; class?: HTMLAttributes['class'] }>()

const isLost = ref(false)
watch([() => props.picture, () => props.read], () => (isLost.value = false))
</script>

<template>
  <span data-testid="panel-picture" :class="cn('relative grid place-items-center overflow-hidden bg-muted text-muted-foreground', props.class)" aria-hidden="true">
    <FileTextIcon v-if="isLost" data-testid="panel-picture-lost" class="size-icon" />
    <img v-else :src="picture" alt="" decoding="async" class="absolute inset-0 size-full object-cover" @error="isLost = true" />
  </span>
</template>
