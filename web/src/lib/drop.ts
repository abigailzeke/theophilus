// Files dragged anywhere the App takes none, outside the conversation and
// the box to type in, are refused: the browser shows no drop there, and
// never opens a file dropped there in the App's place. The conversation
// and the box take theirs first (ConversationView, MessageComposer), as
// their own events, and what they have taken this leaves alone.
//
// refuseStrayDrops() listens on the window, and returns what stops it.

const carriesFiles = (event: DragEvent) => event.dataTransfer?.types.includes('Files') === true

export function refuseStrayDrops(target: Window = window): () => void {
  const over = (event: DragEvent) => {
    if (!carriesFiles(event) || event.defaultPrevented) return
    event.preventDefault()
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'none'
  }
  const drop = (event: DragEvent) => {
    if (carriesFiles(event) && !event.defaultPrevented) event.preventDefault()
  }
  target.addEventListener('dragover', over)
  target.addEventListener('drop', drop)
  return () => {
    target.removeEventListener('dragover', over)
    target.removeEventListener('drop', drop)
  }
}
