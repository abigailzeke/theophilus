// A reader of server-sent event streams: replies, first words and
// notices. It takes the stream in chunks split anywhere, even across a
// line or a character, and returns each event once its terminating blank
// line has arrived. Comment lines, such as the server's keep-alive, are
// skipped. An event whose blank line never arrives, because the stream
// ended first, is never returned.

export interface StreamEvent {
  event: string
  data: string
}

export class EventStreamParser {
  private buffer = ''
  private name = ''
  private data: string[] = []
  private hasData = false
  // Set when a chunk ends in a carriage return, so a line feed at the
  // start of the next chunk is part of the same line ending.
  private skipLineFeed = false

  push(text: string): StreamEvent[] {
    const events: StreamEvent[] = []
    let chunk = text
    if (this.skipLineFeed && chunk.startsWith('\n')) chunk = chunk.slice(1)
    this.skipLineFeed = false
    this.buffer += chunk
    for (;;) {
      const end = this.buffer.search(/[\r\n]/)
      if (end < 0) break
      const line = this.buffer.slice(0, end)
      let next = end + 1
      if (this.buffer[end] === '\r') {
        if (next < this.buffer.length) {
          if (this.buffer[next] === '\n') next += 1
        } else {
          this.skipLineFeed = true
        }
      }
      this.buffer = this.buffer.slice(next)
      const event = this.line(line)
      if (event) events.push(event)
    }
    return events
  }

  private line(line: string): StreamEvent | null {
    if (line === '') {
      if (!this.hasData) {
        this.name = ''
        return null
      }
      const event = { event: this.name || 'message', data: this.data.join('\n') }
      this.name = ''
      this.data = []
      this.hasData = false
      return event
    }
    if (line.startsWith(':')) return null
    const colon = line.indexOf(':')
    const field = colon < 0 ? line : line.slice(0, colon)
    let value = colon < 0 ? '' : line.slice(colon + 1)
    if (value.startsWith(' ')) value = value.slice(1)
    if (field === 'event') this.name = value
    else if (field === 'data') {
      this.data.push(value)
      this.hasData = true
    }
    return null
  }
}

// Reads a response body to its end, passing each event to onEvent and
// calling onBytes for every chunk, comments included. Returns 'stopped'
// when onEvent returns true, and 'ended' when the stream ends. A
// connection that breaks part way counts as the end; it does not throw.
export async function readEventStream(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: StreamEvent) => boolean | void,
  onBytes?: () => void,
): Promise<'ended' | 'stopped'> {
  const reader = body.getReader()
  const decoder = new TextDecoder('utf-8')
  const parser = new EventStreamParser()
  try {
    for (;;) {
      let result: ReadableStreamReadResult<Uint8Array>
      try {
        result = await reader.read()
      } catch {
        return 'ended'
      }
      if (!result.done) onBytes?.()
      const text = result.done ? decoder.decode() : decoder.decode(result.value, { stream: true })
      for (const event of parser.push(text)) {
        if (onEvent(event) === true) {
          reader.cancel().catch(() => undefined)
          return 'stopped'
        }
      }
      if (result.done) return 'ended'
    }
  } finally {
    try {
      reader.releaseLock()
    } catch {
      // The reader was cancelled, and holds no lock.
    }
  }
}
