"""Layout for --support-test only: rows of a fixed number of washers, with short
rows sharing a line. The usual layout is in layout.py."""

from __future__ import annotations

from socket_washers.layout import Bed, BedsBuilder, Row, RowBuilder
from socket_washers.washer import Washer


def split_rows(washers: list[Washer], per_row: int) -> list[Row]:
    """Consecutive washers in rows of `per_row` (the last row may be shorter)."""
    rows: list[Row] = []
    for i in range(0, len(washers), per_row):
        builder = RowBuilder()
        for w in washers[i : i + per_row]:
            builder.add(w)
        rows.append(builder.build())
    return rows


def stack_rows_side_by_side(
    rows: list[Row], layout_width: float, bed_length: float
) -> list[Bed]:
    """Like layout.stack_rows, but short rows share a line, left to right, ROW_GAP
    apart."""
    builder = BedsBuilder(layout_width, bed_length)
    for row in rows:
        if builder.fits_on_last_line(row):
            builder.add_to_last_line(row)
        else:
            builder.add_line(row)
    return builder.build()
