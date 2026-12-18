<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { CircleAlertIcon } from '@lucide/vue'
import { cn } from '@/lib/utils'
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  class?: HTMLAttributes['class']
  errors?: Array<string | { message: string | undefined } | undefined>
  // An alert, announced as it comes; or, when false, a field's own
  // sentence that the field names by aria-describedby, heard as the field
  // takes the focus, as a form that refuses a field moves its focus there.
  alert?: boolean
}>(), {
  alert: true,
})

const content = computed(() => {
  if (!props.errors || props.errors.length === 0)
    return null

  const uniqueErrors = [
    ...new Map(
      props.errors
        .filter(Boolean)
        .map((error) => {
          const message = typeof error === 'string' ? error : error?.message
          return [message, error]
        }),
    ).values(),
  ]

  if (uniqueErrors.length === 1 && uniqueErrors[0]) {
    return typeof uniqueErrors[0] === 'string' ? uniqueErrors[0] : uniqueErrors[0].message
  }

  return uniqueErrors.map(error => typeof error === 'string' ? error : error?.message)
})
</script>

<template>
  <div
    v-if="$slots.default || content"
    :role="alert ? 'alert' : undefined"
    data-slot="field-error"
    :class="cn('text-destructive text-sm font-medium flex items-start gap-1.5', props.class)"
  >
    <CircleAlertIcon class="mt-0.5 size-icon-sm shrink-0" :stroke-width="1.75" aria-hidden="true" />
    <span class="min-w-0">
      <slot v-if="$slots.default" />

      <template v-else-if="typeof content === 'string'">
        {{ content }}
      </template>

      <ul v-else-if="Array.isArray(content)" class="ml-4 flex list-disc flex-col gap-1">
        <li v-for="(error, index) in content" :key="index">
          {{ error }}
        </li>
      </ul>
    </span>
  </div>
</template>
