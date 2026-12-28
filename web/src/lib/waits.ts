// How long the App waits before it asks the server again for what it could not
// have.
//
// WAITS: the wait after the first failure in a row, after the second and so on,
// in milliseconds. The stream of notices and the reads that a notice asks for
// (lib/live.ts) go on with the last of them for as long as they fail.

export const WAITS = [1000, 2000, 4000, 8000, 16000, 30000]
