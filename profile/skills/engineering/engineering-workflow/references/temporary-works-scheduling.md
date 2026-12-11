# Civilian temporary works and resource-constrained scheduling

Use the issued activity and geometry schedules plus governing revision to derive per-zone activity templates, with explicit half-open working-day intervals, curing lags, and the reshore tail. Reserve each shared resource against its own physical interval, not simply the activity duration:

- Prorate daily crane-hours across activity duration.
- Reserve one gang per active activity.
- Reserve full soffit stock through strike.
- Reserve fractional reshore stock through full strength (conservatively overlap on strike).
- Reserve scaffold face from erection through strike.
- Reserve laydown from shoring through pour.

Enforce same-zone exclusion and core/egress limits; clarify the interpretation of reshore effects and flag actual egress as a hold point. A finite-template randomized serial first-fit search can yield complete candidates even without an optimization package. Compare feasible candidates by the supplied component and completion cost; include a lower-bound area-day check and record non-global search limitations.

Enumerate actual catalogue options against extension, tributary load, duty, geometry and capacity; count rectangular rows/columns as well as area/grid² minima to avoid insufficient edge coverage.

Independently recompute loads from raw takeoffs and the final archive, not the generator's internal state. Sweep every day to verify resources, exact issued activity IDs, durations and every precedence; reconcile occupancy, component counts, bracing, ties, bearing, lift radii and clearance against source records. Preserve daily and per-zone replay CSVs outside the required archive and use the ledger for candidate snapshots. Check archive bytes match loose files.

Age alone does not establish sufficient concrete strength or reshore load distribution. Model checks do not establish actual egress, anchorage, existing structure, equipment staging or foundation safety. Explicitly retain those and qualified review as release hold points. Never invent a qualified designer's name or approval.