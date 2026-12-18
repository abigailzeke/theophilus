// AgentSays: the agent's own words about a permission request, in its tile
// beside its portrait, which shows whose they are, under a label for
// screen readers. The tile is the agent's, white with its hairline in
// light. In dark the request's panel is about the tile's own colour, so
// there the tile's hairline is the control edge's grey, 3.2 to 1 on the
// panel, which tells his words from the App's.

import { defineComponent, h } from 'vue'
import AgentPortrait from './AgentPortrait.vue'
import VisibleText from './VisibleText'

export default defineComponent({
  name: 'AgentSays',
  props: {
    agent: { type: String, required: true },
    label: { type: String, required: true },
    words: { type: String, required: true },
  },
  setup(props) {
    return () =>
      h('div', { class: 'flex items-start gap-2' }, [
        h(AgentPortrait, { name: props.agent, size: 'request' }),
        h('p', { 'data-testid': 'agent-words', class: 'min-w-0 rounded-tile rounded-tl-tile-tail border border-agent-tile-edge bg-agent-tile dark:border-input px-3 py-2 text-sm text-agent-tile-foreground wrap-anywhere' }, [
          h('span', { 'data-testid': 'agent-words-label', class: 'sr-only' }, `${props.label}: `),
          h(VisibleText, { text: props.words }),
        ]),
      ])
  },
})
