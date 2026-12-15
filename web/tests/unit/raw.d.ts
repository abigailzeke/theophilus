// A file read whole as text, by the bundler's "?raw", in a unit test.
declare module '*?raw' {
  const text: string
  export default text
}
