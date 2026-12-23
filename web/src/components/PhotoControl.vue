<script setup lang="ts">
// PhotoControl: chooses, changes or removes the agent's photo, under the
// agent's portrait, at the first start and in the agent's dialog.
// A chosen picture is prepared here on a canvas, as lib/photo.ts says, and
// only the prepared JPEG is sent: the chosen file never leaves the device.
// Each control is its own button, named by its text and reachable by
// keyboard; the file input is never in the way. The outcome is announced
// to screen readers, and a failure is shown in its own sentence. A change
// goes to store.photoChanged(), and every portrait then shows it. It says
// by `busy` while a photo is being set or removed, so that what holds it
// can stay until the outcome is said.
//
// As A draws it: outline pills side by side about the portrait's middle,
// wrapping when they do not fit, each wrapping its own words within the row
// where the text is large, and a failure in red with its icon under them.
// While there is no photo, what its caller says of that, if anything,
// stands between the two.
import { unrefElement } from '@vueuse/core'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import { store } from '../app'
import type { Refusal, Unreachable } from '../lib/api'
import { preparePhoto, removePhoto, sendPhoto } from '../lib/photo'
import { W } from '../lib/words'

// `photo`: the stored photo's version, or null for none.
const props = defineProps<{ photo: string | null }>()
const emit = defineEmits<{ busy: [isBusy: boolean] }>()

const has = computed(() => Boolean(props.photo))
const busy = ref<'setting' | 'removing' | null>(null)
watch(busy, (now) => emit('busy', now !== null), { immediate: true })
const sentence = ref<string | null>(null)
const said = ref('')
const field = ref<HTMLInputElement | null>(null)
const chooser = useTemplateRef<InstanceType<typeof Button>>('chooser')

function failure(result: Refusal | Unreachable): string {
  if (result.kind === 'unreachable') return W.photo.unreachable
  if (['too_large', 'not_a_photo', 'photo_unreadable', 'too_many_pixels'].includes(result.error)) return W.photo.refused
  return W.photo.failed
}

function choose() {
  if (busy.value) return
  sentence.value = null
  field.value?.click()
}

async function chosen() {
  const given = field.value?.files?.[0] ?? null
  if (field.value) field.value.value = ''
  if (!given || busy.value) return
  busy.value = 'setting'
  sentence.value = null
  said.value = ''
  try {
    let prepared: Blob
    try {
      prepared = await preparePhoto(given)
    } catch {
      sentence.value = W.photo.unreadable
      return
    }
    const result = await sendPhoto((input, init) => fetch(input, init), prepared)
    if (result.ok) {
      store.photoChanged(result.data.photo)
      said.value = W.photo.set
    } else {
      sentence.value = failure(result)
    }
  } finally {
    busy.value = null
  }
}

async function remove() {
  if (busy.value) return
  busy.value = 'removing'
  sentence.value = null
  said.value = ''
  try {
    const result = await removePhoto((input, init) => fetch(input, init))
    if (result.ok) {
      store.photoChanged(null)
      said.value = W.photo.removed
      // The Remove button is gone, so move the focus to the button that
      // chooses a photo.
      await nextTick()
      unrefElement(chooser)?.focus({ preventScroll: true })
    } else {
      sentence.value = failure(result)
    }
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div data-testid="photo-control" class="flex flex-col items-center gap-3 text-center">
    <input ref="field" class="sr-only" type="file" accept="image/*" tabindex="-1" aria-hidden="true" @change="chosen" />
    <div data-testid="photo-buttons" class="flex flex-wrap justify-center gap-2">
      <Button
        ref="chooser"
        data-testid="photo-choose"
        variant="outline"
        type="button"
        class="max-w-full whitespace-normal"
        :aria-busy="busy === 'setting' ? 'true' : undefined"
        @click="choose"
      >
        {{ busy === 'setting' ? W.photo.setting : has ? W.photo.change : W.photo.choose }}
      </Button>
      <Button
        v-if="has"
        data-testid="photo-remove"
        variant="outline"
        type="button"
        class="max-w-full whitespace-normal"
        :aria-busy="busy === 'removing' ? 'true' : undefined"
        @click="remove"
      >
        {{ busy === 'removing' ? W.photo.removing : W.photo.remove }}
      </Button>
    </div>
    <slot v-if="!has" />
    <FieldError v-if="sentence">{{ sentence }}</FieldError>
    <p class="sr-only" role="status">{{ said }}</p>
  </div>
</template>
