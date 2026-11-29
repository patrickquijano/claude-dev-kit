# Report formats

Tables for each report type, how their counts are computed, and the truncation wording. Every figure is a count of items read; never estimate.

## Contents

- Shared rules · status · assignee · priority · stale · sprint · blocked · Truncation wording · Status draft

## Shared rules

- Count only fetched items. Print `Items read: <n>` above each table.
- Group by the option or assignee name resolved at run time; an item with no value goes in a `(none)` row, never dropped.
- Each table's rows add up to the items counted in it, except the assignee table; a mismatch is fixed or listed under `Open:`.
- An item with several assignees counts once under each, so the assignee table can add up to more than the items read; say so under the table.
- An item the token cannot view comes back as redacted: count it under `(redacted)` and never guess its fields.
- Quote a title in a fenced block, or as inline code in a table cell after removing backticks and `|` from it.

## status

Counts per Status option.

```text
Items read: 134 (complete)
| Status      | Items | Share |
| ----------- | ----- | ----- |
| Todo        | 41    | 31%   |
| In Progress | 22    | 16%   |
| Done        | 68    | 51%   |
| (none)      | 3     | 2%    |
| Total       | 134   | 100%  |
```

Share = items in the row ÷ items read, rounded to a whole percent; rounded shares may not add to exactly 100.

## assignee

Open items (Status not a done meaning) per assignee, most items first.

```text
Items read: 134 (complete); open: 66
| Assignee   | Open items |
| ---------- | ---------- |
| alice      | 21         |
| bob        | 14         |
| (none)     | 31         |
```

## priority

Open items per Priority option, in the scheme's order (Urgent, High, Medium, Low, then `(none)`). No Priority field → say so, name the fields found, and stop this report.

## stale

Open items whose last update is older than the threshold.

```text
Items read: 134 (complete); threshold: 14 days
| Item                  | Status      | Last update | Days idle |
| --------------------- | ----------- | ----------- | --------- |
| `Add retry to sender` | In Progress | 31 days ago | 31        |
```

- Days idle = the day of the fetch minus the item's updated day, whole days. Print the fetch day once under the table.
- Sort by days idle, largest first; list at most 50 rows and state how many more matched.

## sprint

Progress inside one iteration (the one containing the fetch day, or the one the user names).

```text
Iteration: Sprint 4 (14 days, day 9 of 14)
| Status      | Items |
| ----------- | ----- |
| Done        | 12    |
| In Progress | 5     |
| Todo        | 7     |
Done: 12 of 24 (50%)
```

No iteration field → say so and name the fields found; never create one. A number field for effort may be summed per Status; say which field was summed.

## blocked

Open items that carry a blocked signal: a Status option meaning blocked, or a label named like blocked. Print which signal matched, the item (title quoted per the rule above), and its assignee. An item whose signal cannot be read goes under `Open:`.

## Truncation wording

Under any table built from a list that stopped early:

```text
Truncated: read <n> of <totalCount> items; counts cover only those items.
```

Never present a truncated count as the project total.

## Status draft

Only on request. Body: one line for the overall state, the key counts from the tables above, the main risk, and the next step. Pick one status (ON_TRACK, AT_RISK, OFF_TRACK, INACTIVE, or COMPLETE) by the status rule below and give the start and target dates from the latest status update or a Start/Target date field; none found → list that under `Open:`, never invent a date. Print it as a draft; it is never posted.

Status rule, a judgment-based default, not a measurement, computed from the counts read: COMPLETE when every item is in a done status; INACTIVE when no open item changed within the stale threshold; OFF_TRACK when blocked items are over a quarter of the open items; AT_RISK when any blocked or stale items exist, or the sprint is past halfway with under half done; otherwise ON_TRACK. Print the rule that matched.
