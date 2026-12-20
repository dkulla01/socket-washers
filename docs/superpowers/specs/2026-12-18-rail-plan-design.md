# Rail plan: an optional markdown file per run

Revised 2026-12-20. The first version searched every way to split a set over
rails, to suggest the best balanced ones. It worked, but was much more code than
the questions below need. It's in
[PR #3](https://github.com/dkulla01/socket-washers/pull/3), with its
[design](https://github.com/dkulla01/socket-washers/blob/15474a8c09916e16a86994f2ea3a392e30c34d0f/docs/superpowers/specs/2026-12-18-rail-plan-design.md)
and [code](https://github.com/dkulla01/socket-washers/blob/15474a8c09916e16a86994f2ea3a392e30c34d0f/src/socket_washers/rail_plan.py).

## Intent

With `--add-rail-plan`, a run's folder gets a `rail-plan.md` that answers:

- Does this set fit on one rail, and how long a rail?
- How many rails of a given length does it need?
- How many gridfinity units does it take up?
- How many rail nuts and socket holders does it need?

**Non-goals:** the best possible split, mixed rail lengths, reordering sockets to
fit better, planning across several runs, drawer dimensions.

## Facts it relies on

Measured from the published STLs on 2026-12-18:

- Rails come in 1 to 8 units. An n-unit rail is `42 * n - 0.5` mm long, with
  open ends, so the whole length is usable.
- Each washer takes one rail nut and one socket holder. 1/4" drive has its own
  nut; 3/8", 1/2" and 3/4" share the larger one. Nuts are narrower than any
  washer they go with, so only washer widths matter.

## Layouts

Sockets go smallest to largest, filling each rail before starting the next. Every
rail in a layout is the same length. Dividing total width by rail length would
undercount, because a washer can't straddle two rails.

This is done once for each length the widest washer fits on, then:

1. For each number of rails, only the shortest length is kept. It leaves the
   least room for a lopsided split.
2. Layouts with fewer than 3 sockets on any rail are dropped, except the one with
   the fewest rails, so there's always an answer.

For metric 8 to 19:

| Rails needed | Rail length (units) | Sockets (front to back) |
|---|---|---|
| 1 | 7 | 8–19 |
| 2 | 4 | 8–14 / 15–19 |
| 4 | 2 | 8–10 / 11–13 / 14–16 / 17–19 |

Widths are compared with a tiny tolerance so float rounding can't add a rail. A
washer wider than the longest rail is an error, before anything is rendered.

## Command line

Unchanged from the first version:

- `socket-washers --metric 8 10 12 --add-rail-plan`: make the washers and the plan.
- `socket-washers --add-rail-plan out/my-set`: add a plan to a finished run, from
  its `run.json`. Nothing is rendered.
- Every run writes `run.json`: the drive, the socket type, and each washer's
  label, size and width.
- An existing `rail-plan.md` is never overwritten, in case it has notes in it.
