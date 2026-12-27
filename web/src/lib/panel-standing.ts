// Where the user stood on the dashboard as a file listed in an opened panel was
// opened to be read. The dashboard's view says it with the file, the App keeps
// it while the file is read, and gives it back on the way back, and reads
// nothing of it (DashboardView.vue, backToPanel()).

export interface PanelStanding {
  // The panel, by its ID, and the file whose row was pressed, by its path under
  // outputs/, which stays as it is written again.
  panel: string
  file: string
  // How far the page was scrolled, and how far the panel over it.
  page: number
  scrolled: number
}
