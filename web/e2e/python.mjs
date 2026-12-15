// The Python that runs a drive's server: PYTHON, from the environment. A
// drive run without it stops with one line, before it starts anything.

export function python() {
  const given = process.env.PYTHON
  if (given) return given
  console.error("PYTHON is not set: set it to a Python with Theophilus's dependencies installed, such as the project's .venv/bin/python.")
  process.exit(1)
}
