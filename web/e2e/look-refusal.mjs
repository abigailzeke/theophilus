// What the look tool will not compare or read: a capture that is not whole,
// a record that will not open, a declare file it cannot read. Its message
// names what and where; look.mjs prints it and ends 2.
export class Refusal extends Error {}
