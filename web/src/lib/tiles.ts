// The conversation's tiles, as A draws them, in one place: each speaker's
// tone, open or earlier; the ring drawn round what a message shows while
// its control has the keyboard's focus; the kit's focus ring on a tile
// that is itself a control; the corners of a grid of pictures; and the
// size of a picture alone. The tiles of words (ConversationView,
// AgentTile) and the tiles of files (FileCard, MessageFiles) take them
// from here alike.

export type Side = 'user' | 'agent'

// Each speaker's tile, its edge, its fill and its words: her green and his
// white with its hairline, and an earlier session's, quiet, her pale green
// and his pale grey.
const TONES = {
  user: 'border-transparent bg-user-tile text-user-tile-foreground',
  agent: 'border-agent-tile-edge bg-agent-tile text-agent-tile-foreground',
  quietUser: 'border-transparent bg-primary-subtle text-primary-text',
  quietAgent: 'border-transparent bg-muted text-muted-foreground',
} as const

export type Tone = keyof typeof TONES

export const toneOf = (side: Side, quiet = false): Tone => (quiet ? (side === 'user' ? 'quietUser' : 'quietAgent') : side)
export const toneClasses = (tone: Tone): string => TONES[tone]

// The ring drawn round what a message shows while its own control, the
// row's button, has the keyboard's focus (the theme's message-focus).
export const RING = 'message-focus:outline-3 message-focus:outline-offset-2 message-focus:outline-ring'

// The kit's focus ring on a tile that is a control of its own: the
// theme's ring, 3 wide and 2 out, as the kit's round button draws it on
// its face.
export const FOCUS = 'focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring'

// The outer corners of a picture in a grid of `count`, two to a row, the
// first across its row when they are odd in number: the tile's corner at
// each corner of the grid it stands at, and none inside, so that the grid
// reads as one tile.
export function gridCorners(count: number, index: number): string {
  const odd = count % 2 === 1
  const across = odd && index === 0
  const row = odd ? Math.floor((index + 1) / 2) : Math.floor(index / 2)
  const column = odd ? (index + 1) % 2 : index % 2
  const last = odd ? (count - 1) / 2 : count / 2 - 1
  const left = across || column === 0
  const right = across || column === 1
  return [
    row === 0 && left && 'rounded-tl-tile',
    row === 0 && right && 'rounded-tr-tile',
    row === last && left && 'rounded-bl-tile',
    row === last && right && 'rounded-br-tile',
  ]
    .filter(Boolean)
    .join(' ')
}

// A picture alone: at its own proportions, never cropped, as large as fits
// within ALONE, and a square of its width where its sides are not known.
export const ALONE = { width: 256, height: 320 }
export function aloneSize(width: number | null, height: number | null): { width: number; height: number } {
  if (!width || !height) return { width: ALONE.width, height: ALONE.width }
  const scale = Math.min(ALONE.width / width, ALONE.height / height)
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) }
}
