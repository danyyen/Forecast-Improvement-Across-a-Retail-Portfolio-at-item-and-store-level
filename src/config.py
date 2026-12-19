"""Project paths and the handful of business rules that every phase shares.

Anything that a planner would call an "assumption" lives here, so it can be
changed in one place and shows up in the decision log.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw_data"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
OUTPUTS = ROOT / "outputs"

# Planning calendar. Weeks run Monday to Sunday. Partial weeks at the start and
# end of the history are dropped, because a half week looks like a demand crash.
WEEK_START_DAY = "Monday"

# The raw feed ends on a Tuesday (2017-08-15). The last full planning week is the
# one starting 2017-08-07, so that is the forecast origin for every later phase.
LAST_COMPLETE_WEEK = "2017-08-07"

# Promotion flags are blank for every row before this date. Blank means "not
# recorded", not "no promotion", so promotion analysis starts here.
PROMO_TRACKING_START = "2014-04-01"
