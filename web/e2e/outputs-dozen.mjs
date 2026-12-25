// The dozen files under outputs/ that the drive of the Files view walks, and
// the days it holds them to.

// Newest first: each its path under outputs/, the sample it is made of, and
// how many minutes before now it was last changed, over today, yesterday and
// three days before.
export const DOZEN = [
  ['plan.md', 'plan.md', 3],
  ['Florence/days/day-2.md', 'day-2.md', 9],
  ['map.png', 'map.png', 20],
  ['Florence/days/day-1.md', 'day-1.md', 60 * 24 + 5],
  ['packing.txt', 'packing.txt', 60 * 24 + 30],
  ['Florence/fares.csv', 'fares.csv', 60 * 24 + 50],
  ['Florence/photos/duomo.png', 'duomo.png', 60 * 72],
  ['tickets.pdf', 'tickets.pdf', 60 * 72 + 10],
  ['itinerary.docx', 'itinerary.docx', 60 * 72 + 20],
  ['scan.png', 'scan.png', 60 * 96],
  ['notes/ideas.txt', 'ideas.txt', 60 * 120],
  ['budget.csv', 'budget.csv', 60 * 120 + 15],
]

// Whether the view's days, by their headings from the top, are the dozen's.
export const daysHeld = (days) => days.length >= 3 && days.length <= 6 && days[0] === 'Today'
