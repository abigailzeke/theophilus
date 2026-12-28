import { createCn } from 'cn/config'

// cn, told the names of Direction A's own in theme.css that its defaults
// would not take for what they are, so that two classes of one kind merge
// as Tailwind's own do: a size of A's text is a size and not a colour, and
// a shadow of A's a shadow and not a shadow's colour.
export const cn = createCn({
  extend: {
    theme: {
      text: ['control', 'label', 'field', 'figure', 'lead'],
      tracking: ['label'],
      spacing: ['target', 'face', 'mark', 'field', 'icon', 'icon-sm', 'portrait-top', 'portrait-message', 'portrait-opening', 'portrait-names'],
      container: ['column', 'column-form', 'dialog', 'panel', 'note'],
      aspect: ['portrait'],
      radius: ['control', 'segments', 'field', 'tile', 'tile-tail', 'card', 'composer', 'dialog', 'notice', 'well', 'portrait', 'panel'],
      shadow: ['control', 'glass', 'composer', 'card', 'menu', 'dialog', 'focus-within'],
      ease: ['standard', 'enter', 'exit'],
    },
    classGroups: {
      duration: [{ duration: ['fast', 'base', 'slow'] }],
      gap: [{ gap: ['panel'] }],
      z: [{ z: ['top', 'menu', 'dialog'] }],
    },
  },
})
