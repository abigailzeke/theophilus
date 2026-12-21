<script setup lang="ts">
// FilePreview: a picture chosen for a message, drawn on a canvas before it
// is sent, since the page's policy shows no picture from the device
// itself: the middle square of its prepared JPEG, as lib/photo.ts crops
// one, at the size it is drawn and the screen's density. It is decoded
// small, at that size, by createImageBitmap's resize where the browser has
// it, and whole where it has not. The canvas is for the eye alone:
// whoever draws it names the picture.
import { onMounted, ref, watch } from 'vue'
import { cropOf } from '../lib/photo'

const props = defineProps<{ source: Blob }>()

const canvas = ref<HTMLCanvasElement | null>(null)
// The draw in hand: a later one passes over an earlier that ends after it.
let drawing = 0

async function draw() {
  const mine = ++drawing
  const element = canvas.value
  const side = element ? Math.round(element.getBoundingClientRect().width * (window.devicePixelRatio || 1)) : 0
  if (!element || !side || typeof createImageBitmap !== 'function') return
  let bitmap: ImageBitmap
  try {
    bitmap = await smallOf(props.source, side)
  } catch {
    return
  }
  try {
    const context = element.getContext('2d')
    if (mine !== drawing || !context || !bitmap.width || !bitmap.height) return
    const crop = cropOf(bitmap.width, bitmap.height, Math.max(bitmap.width, bitmap.height))
    element.width = side
    element.height = side
    context.imageSmoothingQuality = 'high'
    context.drawImage(bitmap, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, side, side)
  } finally {
    bitmap.close()
  }
}

// The picture decoded with its short side `side`: at that width, then, for
// a picture wider than high, again at that height.
async function smallOf(source: Blob, side: number): Promise<ImageBitmap> {
  const narrow = await createImageBitmap(source, { resizeWidth: side, resizeQuality: 'high' })
  if (narrow.height >= side) return narrow
  narrow.close()
  return createImageBitmap(source, { resizeHeight: side, resizeQuality: 'high' })
}

onMounted(draw)
watch(() => props.source, draw)
</script>

<template>
  <canvas ref="canvas" data-testid="file-preview" width="1" height="1" class="block size-full" aria-hidden="true"></canvas>
</template>
