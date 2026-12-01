"""Optional Chrono event-state model: the two-week simulation, printed. Synthetic data only; no recordings.

  python -I docs/research/chrono_event_simulation.py <repo root>

Two worlds. In both an event runs Friday to Sunday of each week and the first one is unannounced-extended to Monday
10:00. In the second world there is ALSO an event the schedule never announced (Tuesday 06:00 to 23:00). Two
sessions a day alternate between "starts at a summary" (no lobby evidence) and "starts in the lobby" (the first
observation is the fade-in frame, whose icon scores 0.000 even in a live event). Two decisions per session. See
tests/chrono_event_sim.py for the exact rules.

  missed  collecting was False while the event was live: a claimable reward could have been bypassed (must be 0)
  holds   collecting was True while no event was live: an unnecessary operator hold outside an event period
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1])))
from tests import chrono_event_sim as sim

for unannounced in (False, True):
    print("\nschedule wrong: an unannounced Tuesday event exists" if unannounced
          else "\nschedule right (plus the Monday extension)")
    print(f"  {'policy':<28} {'missed':>6} {'holds':>6} {'idle decisions allowed':>24}")
    for name, m in sim.table(unannounced):
        print(f"  {name:<28} {m['missed']:>6} {m['holds']:>6} {m['idle_allowed']:>12} of {m['idle_decisions']:<3} (live decisions {m['live_decisions']})")
