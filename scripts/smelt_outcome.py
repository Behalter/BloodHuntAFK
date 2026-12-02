"""Smelt outcome model (BUG-004): what counts as evidence that a smelt really happened, using quantities that must add up.

DESIGN ARTIFACT, NOT WIRED INTO THE RUNTIME. Nothing imports this module. It is pure: it imports nothing but dataclasses, sends no
input, reads no screen, recognizes nothing and navigates nowhere. It is the quantitative companion of the screen-ordering postcondition
model (it orders screens and checks the storage-full warning); a later, separately reviewed change could use both.

What the evidence base is (docs/research/bug004_smelt_mechanics_baseline.md). One MANUAL smelt, confirmed by the owner, reconciled
exactly: the forge showed the projected proceeds before the click; an ACQUIRED overlay showed the item and the same quantity; the
currency balance rose by exactly that quantity; and the item count fell by the number selected (871 total, 765 selected, 106 left).
That is the only observed smelt. Everything else about the reward item and the list view is an ASSUMPTION and is marked below.

What carries NO weight, ever (tests pin each):
  * `attempted` and `sequence_completed`: the inputs were sent / run_guarded returned True. They say nothing about the outcome.
  * `reward_overlay_seen` alone: the ACQUIRED title is a generic overlay. A reward is only evidence when its item and quantity are
    read AND cross-checked against the projection or the balance.

Two layers, kept apart:
  operation  did a smelt execute, and do the numbers agree?  (reconciliation of reward, projection, balance and item counts)
  overall    the operation AND the storage-full warning: success needs a reconciled operation and the warning positively absent
             (absent AND a next-match screen seen, so absence is not just a missed frame).

Operation statuses (a missing observation is never read as zero, never as agreement, never as disagreement):
  attempted_outcome_unknown   inputs were sent, nothing was observed
  not_attempted               nothing was sent and nothing observed
  no_eligible_equipment       nothing was selected / nothing to smelt
  rewards_ambiguous           an overlay or a reward was seen but cannot be tied to the numbers
  smelted_partially_supported at least one cross-check agrees, none disagrees, others are missing
  smelted_reconciled          every cross-check agrees (the only operation success)
  currency_inconsistent       the reward, projection and balance disagree
  inventory_inconsistent      the item counts disagree
  inventory_and_currency_inconsistent
  contradictory               observations cannot both be true (a reward that lowered the balance; a reward with nothing selected)
  invalid_observation         a value is not a non-negative whole number (corrupt or mis-read)
Overall statuses: success | failed | inconsistent | unverified. Every non-success overall status means stop; nothing here
authorizes a retry, a click or a confirmation.

ASSUMPTIONS (each also a parameter or a flag, not a hidden constant):
  * the reward item is URU SHARD (EXPECTED_REWARD_ITEM, seen in one smelt; pass expected_item=None to stop checking it);
  * the projection shown on the forge before the click equals what is acquired (seen once, exactly);
  * with `same_view` True (the same list view before and after), total_after = total_before - selected_before (seen once).
"""
from dataclasses import dataclass, field

EXPECTED_REWARD_ITEM = "URU SHARD"      # observed in ONE manual smelt; an assumption for any other gear

NUMBER_FIELDS = ("reward_quantity", "projected_proceeds", "balance_before", "balance_after", "selected_before",
                 "total_before", "selected_after", "total_after")


@dataclass(frozen=True)
class SmeltObservation:
    attempted: bool = False                  # inputs were sent: no weight
    sequence_completed: bool = False         # run_guarded returned True: no weight
    reward_overlay_seen: object = None       # the generic ACQUIRED title was seen: no weight alone
    reward_item: object = None               # the item name read from the overlay
    reward_quantity: object = None           # the quantity read from the overlay
    projected_proceeds: object = None        # the figure the forge showed BEFORE the smelt click
    balance_before: object = None
    balance_after: object = None
    selected_before: object = None           # items selected before the click
    total_before: object = None              # items listed before the click
    selected_after: object = None
    total_after: object = None
    same_view: object = None                 # True only if the list view (filter) was the same before and after
    storage_warning_after_launch: object = None   # True / False / None
    next_match_seen: object = None                # True / False / None


@dataclass(frozen=True)
class Outcome:
    operation: str
    overall: str
    reasons: tuple = ()
    missing: tuple = ()
    checks: dict = field(default_factory=dict)


def _whole(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _known(*values):
    return all(v is not None for v in values)


def _checks(o):
    """Each check is True (agrees), False (disagrees) or None (cannot be assessed). Never guessed."""
    c = {}
    c["projection_matches_reward"] = (o.projected_proceeds == o.reward_quantity
                                      if _known(o.projected_proceeds, o.reward_quantity) else None)
    c["balance_rose_by_reward"] = (o.balance_after - o.balance_before == o.reward_quantity
                                   if _known(o.balance_before, o.balance_after, o.reward_quantity) else None)
    bounds = []
    if _known(o.selected_before, o.total_before):
        bounds.append(o.selected_before <= o.total_before)
    if _known(o.selected_after, o.total_after):
        bounds.append(o.selected_after <= o.total_after)
    c["selection_within_list"] = (all(bounds) if bounds else None)
    c["remainder_matches"] = ((o.total_after == o.total_before - o.selected_before)
                              if (o.same_view is True and _known(o.total_before, o.selected_before, o.total_after))
                              else None)
    if o.reward_overlay_seen is True and _known(o.reward_item, o.reward_quantity):
        c["reward_content_read"] = True
    elif o.reward_overlay_seen is True:
        c["reward_content_read"] = False
    else:
        c["reward_content_read"] = None
    return c


def evaluate(o, expected_item=EXPECTED_REWARD_ITEM):
    invalid = [n for n in NUMBER_FIELDS if getattr(o, n) is not None and not _whole(getattr(o, n))]
    if invalid:
        return Outcome("invalid_observation", "inconsistent", tuple("invalid_value:" + n for n in invalid))

    checks = _checks(o)
    no_eligible = (o.selected_before == 0) or (o.total_before == 0)
    reward_present = (o.reward_quantity or 0) > 0 or (o.reward_overlay_seen is True and o.reward_item is not None)

    contradictions = []
    if _known(o.balance_before, o.balance_after) and o.balance_after < o.balance_before and (
            o.reward_overlay_seen is True or (o.reward_quantity or 0) > 0):
        contradictions.append("balance_fell_after_reward")
    if no_eligible and reward_present:
        contradictions.append("reward_without_eligible_equipment")

    currency_bad = checks["projection_matches_reward"] is False or checks["balance_rose_by_reward"] is False
    inventory_bad = checks["selection_within_list"] is False or checks["remainder_matches"] is False
    reasons = []
    if checks["projection_matches_reward"] is False:
        reasons.append("projection_differs_from_reward")
    if checks["balance_rose_by_reward"] is False:
        reasons.append("balance_change_differs_from_reward")
    if checks["selection_within_list"] is False:
        reasons.append("selection_exceeds_list")
    if checks["remainder_matches"] is False:
        reasons.append("remaining_items_differ_from_total_minus_selected")

    observed_any = any(getattr(o, f) is not None for f in (
        "reward_overlay_seen", "reward_item", "reward_quantity", "projected_proceeds", "balance_before", "balance_after",
        "selected_before", "total_before", "selected_after", "total_after"))
    unexpected_item = (expected_item is not None and o.reward_item is not None and o.reward_item != expected_item)
    cross = [checks["projection_matches_reward"], checks["balance_rose_by_reward"]]
    needed = ("reward_item", "reward_quantity", "projected_proceeds", "balance_before", "balance_after", "selected_before",
              "total_before", "total_after")
    missing = tuple(n for n in needed if getattr(o, n) is None) + (("same_view",) if o.same_view is not True else ())

    if contradictions:
        operation, reasons = "contradictory", contradictions + reasons
    elif currency_bad and inventory_bad:
        operation = "inventory_and_currency_inconsistent"
    elif currency_bad:
        operation = "currency_inconsistent"
    elif inventory_bad:
        operation = "inventory_inconsistent"
    elif no_eligible:
        operation, reasons = "no_eligible_equipment", ["nothing_selected_or_listed"]
    elif o.reward_overlay_seen is True and (checks["reward_content_read"] is False or unexpected_item):
        operation = "rewards_ambiguous"
        reasons = ["unexpected_reward_item"] if unexpected_item else ["generic_overlay_without_item_and_quantity"]
    elif reward_present and not any(x is True for x in cross):
        operation, reasons = "rewards_ambiguous", ["reward_not_cross_checked"]
    elif (all(x is True for x in cross) and checks["remainder_matches"] is True
          and checks["selection_within_list"] is True and checks["reward_content_read"] is True
          and (o.reward_quantity or 0) > 0):
        operation = "smelted_reconciled"
    elif any(x is True for x in cross) and (o.reward_quantity or 0) > 0:
        operation, reasons = "smelted_partially_supported", ["cross_checks_missing:" + ",".join(missing)]
    elif observed_any:
        operation, reasons = "rewards_ambiguous", ["observations_do_not_establish_a_smelt"]
    else:
        operation = "attempted_outcome_unknown" if (o.attempted or o.sequence_completed) else "not_attempted"
        reasons = ["no_outcome_observed"]

    if o.storage_warning_after_launch is True:
        storage = "returned"
    elif o.storage_warning_after_launch is False and o.next_match_seen is True:
        storage = "absent_confirmed"
    elif o.storage_warning_after_launch is False:
        storage = "absent_unconfirmed"
    else:
        storage = "unchecked"

    if operation in ("contradictory", "inventory_inconsistent", "currency_inconsistent",
                     "inventory_and_currency_inconsistent"):
        overall = "inconsistent"
    elif storage == "returned":
        overall = "failed"
        reasons = reasons + [{"smelted_reconciled": "smelted_but_storage_still_full",
                              "no_eligible_equipment": "storage_full_and_no_eligible_equipment"}.get(
                                  operation, "storage_still_full_smelt_not_reconciled")]
    elif operation == "smelted_reconciled" and storage == "absent_confirmed":
        overall = "success"
        missing = ()
    else:
        overall = "unverified"
        if operation == "smelted_reconciled":
            reasons = reasons + ["storage_check_" + storage]
    if operation == "smelted_reconciled":
        missing = () if storage == "absent_confirmed" else (("storage_warning_check",) if storage == "unchecked"
                                                           else ("next_match_seen",) if storage == "absent_unconfirmed"
                                                           else ())
    return Outcome(operation, overall, tuple(reasons), missing, dict(checks, storage=storage))
