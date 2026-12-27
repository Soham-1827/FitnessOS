# Design system

Direction: **an instrument, not a dashboard.** Swiss editorial layout with the restraint of a Braun panel. One sentence
leads each page, hairlines do the dividing, and every quantity is read off the same ruled scale.

Tokens live in `frontend/src/app/globals.css` and nowhere else. Components use the token names below, never hex values.

## Colour

| Token | Dark (default) | Light | Use |
|---|---|---|---|
| `bg` | `#0A0A0A` | `#FAFAFA` | page |
| `surface` | `#111111` | `#FFFFFF` | sidebar, inputs, dialogs |
| `raised` | `#191919` | `#F1F1F2` | hover, selected |
| `line` | `#222222` | `#E4E4E7` | 1px hairlines between things |
| `mark` | `#6E6E6E` | `#8A8A8A` | field underlines, scale ticks, daily values in charts (3:1 or better) |
| `ink` | `#EDEDED` | `#111111` | text, primary buttons, 7-day average line |
| `label` | `#888888` | `#666666` | labels, captions, axis text |
| `good` | `#10B981` | `#047857` | on track |
| `caution` | `#F59E0B` | `#A64B08` | caution |
| `alert` | `#F43F5E` | `#BE123C` | missed, recovery needed, destructive |

- `label` passes WCAG AA for small text on all three dark surfaces (4.96 to 5.58). Do not go darker for text.
- The light theme uses darker steps of the same hues because the dark ones fall to 2.5:1 on white.
- `good`, `caution` and `alert` state a fact about the user's data. They never decorate, and never mark a chart series.
- Colour is never the only signal. A tone always comes with a word, and a change always has an arrow. Takeaways carry no
  colour at all: their titles already say what is off.

## Type

Geist for words, Geist Mono with tabular figures for every number, unit and time. Both self-hosted from the `geist` package.

| Step | Size / line | Use |
|---|---|---|
| `display` | 28 to 44 px / 1.08, weight 500, -0.035em | the day's recommendation. One per page, at most |
| `figure` | 56 to 72 px / 1, mono, weight 400 | readiness. One per page, at most |
| `title` | 20 px / 28 | page title, dialog title |
| `reading` | 28 px / 32, mono | main value of a section |
| `body` | 15 px / 24 | text |
| `small` | 13 px / 20 | labels, table cells, controls |
| `micro` | 12 px / 16 | units, axis ticks. Nothing is smaller |

Sentence case everywhere. No letter-spaced capitals.

## Space and shape

- 4 px base. Inside a group 8 or 12, between groups 24, between sections 48 (40 on phones).
- A section starts with a hairline and its heading. There are no cards, and no coloured edges on blocks of text.
- Rows change layout by the width of their section (`@container`), not of the window: the same list is wide on one page and
  narrow on another.
- Radius: 4 px on controls, 6 px on dialogs, 0 on everything else. No shadows, blur or gradients.
- Sidebar 208 px from 1024 px up. Below that, a top bar with the four views. Content is at most 1120 px wide.
- Touch targets are at least 44 px high on phones, 32 px with a pointer.

## Components

- **Scale** (the signature element). A hairline with ticks every 10%, a 2 px fill up to the value, and a needle at the value.
  A target is a taller tick with a label. When today's target differs from the base one, both ticks are drawn. Passing the
  target moves the needle past the tick; the scale never clips.
- **Button.** `primary` is ink on bg, one per region. `secondary` has a hairline border. `quiet` is text only.
  `link` is underlined, for an action inside a sentence or notice. `danger` is alert-coloured text with a hairline border. Labels say what happens: "Save check-in", not "Submit".
- **Field.** Visible label above, underline in `mark`, error text below in `alert`, tied with `aria-describedby`.
- **Choice.** A row of radio inputs drawn as segments. Arrow keys work because they are real radios.
- **Dialog.** Fetched on demand. Native `<dialog>` with `showModal()`: focus is trapped, Escape closes, focus returns to the opener.
- **Toast.** One line, bottom of the screen, polite live region. Undo stays 10 s, pauses on hover and focus, and also answers
  to Ctrl/Cmd+Z.
- **Loading.** Placeholders have the size of what replaces them: ruled lines for rows and charts, solid bars for headings.
  A list waits for everything it needs, such as the timezone, before the placeholder goes. A refetch keeps the old data.
  Anything that arrives late, like the demo notice, has a place that pushes nothing.
- **Focus.** 2 px ink outline, 2 px offset, on everything focusable.
- **Motion.** 120 ms colour changes and one 400 ms needle move. Off under `prefers-reduced-motion`.

## Charts

- Two series, two weights of neutral: the daily value in `mark`, the 7-day average in `ink` at 1.5 px. No hue, no legend box; one
  key above the charts explains both.
- **Totals are bars** (steps, sleep, energy balance, weekly volume), from zero. **Readings are dots** (HRV, resting heart rate,
  weight, e1RM), on an axis fitted to the data. Bars are 4 px wide. Axes end on round numbers (`charts/axis.ts`).
- A target is a dashed `label` line. Its number is in the panel heading, where it cannot collide with data.
- `null` is a gap. Lines never bridge it and bars never sit at zero for it.
- One y axis, horizontal hairline grid, three to five ticks, no axis line. Never two scales on one plot: e1RM and volume are two charts.
- Hover, or focus and the arrow keys, shows a crosshair and one readout with the date, daily value, average and target. The same data is one click away as a table.
- Recharts is loaded only by the pages that chart, after first paint.

## Words

- Missing data reads "No data". It is never 0, a dash or blank.
- Hours of sleep are decimal ("7.4 h"), as in the sentences the API writes.
- Dates are "Sun 27 Dec" and times are 24-hour, in the timezone the API returns.
- An error says what happened and what to do next. No exclamation marks, no praise, no em dashes.
- Readiness is a training guide, not a medical measure, and the page says so once.

## Accessible names

Tests select by role and name, so these are part of the contract.

| Where | Role and name |
|---|---|
| Views | `link` Today, Gym, Trends, Events & Goals; `heading` level 1 with the same names |
| Quick add | `button` "Quick add"; `dialog` "Quick add"; `textbox` "What did you do?"; `button` "Save entry"; preview is `status` "Preview"; examples are `button`s with the phrase as name |
| Toast | `region` "Notifications"; `button` "Undo", or "Try again" after a failed save |
| Theme | `button` "Use light theme" / "Use dark theme" |
| Demo data | `region` "Demo data"; `button` "Remove demo data"; `dialog` "Remove demo data?" with a `button` "Remove demo data" |
| Today | `region` "Recommendation", "Readiness", "Check-in", "Water", "Calories and macros", "Done today", "Takeaways", "Last 7 days", "Next 48 hours", "Streaks" |
| Today, timezone differs | `region` "Timezone"; `button` "Use Asia/Kolkata" (the browser's zone), "Keep UTC" (the saved zone) |
| Water | `button` "Add 250 ml", "Add 500 ml"; `meter` "Water" with the total in `aria-valuenow` |
| Check-in | groups whose names start with "Energy", "Soreness", "Adherence", each with `radio` 1 to 5; `button` "Save check-in", then "Edit check-in" |
| AI takeaways | `button` "Refresh takeaways", only when they are out of date or failed |
| Gym | `region` "This week", "Exercise progress", "Sessions", "Weekly plan"; `button` "Log workout", "Edit plan", "Save plan", "Show all 16 exercises", "Show older sessions"; `combobox` "Exercise"; each session is an `article` named "Pull, Yesterday" with `button` "Edit sets", "Delete" |
| Plan form | `textbox` "Monday session"; `combobox` "Monday focus", "Monday intensity" |
| Workout dialog | `dialog` "Log workout"; `textbox` "Workout name"; per exercise a `group` "Exercise 1" with `combobox` "Exercise"; fields "Reps, set 1", "Weight in kg, set 1", "RPE, set 1"; `checkbox` "Warm-up, set 1"; `button` "Repeat last set", "Add exercise", "Save workout"; `dialog` "Delete workout?" |
| Trends | `link` "7 days", "30 days", "90 days"; `button` "Show tables" / "Show charts"; a `region` per metric holding a `group` such as "Sleep chart" |
| Events | `button` "Add event" on the page and as the submit button of `dialog` "Add event"; `dialog` "Edit event" with `button` "Save event"; `dialog` "Delete event?" with `button` "Delete event"; fields "Event name", "Starts", "Ends (optional)", "Notes (optional)" |
| Goals and import | `region` "Goals", "Apple Health"; `button` "Save goals"; file input "Apple Health export"; the result is a `status`, a failure an `alert` |
| API not reachable | `heading` "The API is not answering"; `button` "Try again" |
