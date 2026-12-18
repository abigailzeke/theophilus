// The App's own note in the conversation, as A draws it: an outline on the
// ground, centred, in the App's small words, with the seal before its line,
// and never beside a portrait, so that no message can take its form. Its
// words take the tone the caller gives them. NoteLine draws one, and
// ConversationView the notes of a session's end, of an unsaved session, of
// an empty conversation and of the newest messages alone.
export const NOTE = {
  box: 'flex max-w-[min(100%,--spacing(120))] flex-col items-center gap-1 self-center rounded-notice border border-app-edge bg-app-fill px-4 py-2 text-center font-heading text-sm',
  says: 'max-w-full wrap-anywhere',
  seal: 'mr-1.5 size-icon-sm align-text-bottom',
}
