"""Operations for structured Assist tools. Never execute model-supplied commands."""

from dataclasses import dataclass
from datetime import datetime
from time import monotonic

from .inventory import Ambiguous, Inventory, Problem, key, name, spoken
from .speech import Dialogue, Reply, Request, Session

CONFIRM_SECONDS = 120


@dataclass(frozen=True)
class Turn:
    """Only the conversation layer can supply these values."""

    conversation: str
    current: datetime
    previous: datetime | None
    text: str


def set_quantity(inv: Inventory, args):
    item = inv.item(args["item"])
    spots = item["spots"]
    if location := args.get("location"):
        ids = inv.descendants(inv.lookup_place(location))
        spots = [s for s in spots if s["at"] in ids]
    if len(spots) != 1:
        raise Problem("Please specify one current location for this count.")
    spot = spots[0]
    spot["qty"] = args["quantity"]
    return Reply(f"Recorded {spot['qty']} {item['name']} in {inv.say(spot['at'])}.")


def create_location(inv, args):
    pid = inv.resolve(args["location"], create=True)
    if inv.places[pid].get("area_id"):
        raise Problem("Choose a storage location inside the room.")
    where = inv.say(pid)
    if any(k in args for k in ("rows", "columns", "letters_across")):
        added = inv.add_grid(
            pid,
            args.get("rows", 0),
            args.get("columns", 0),
            letters_across=args.get("letters_across"),
        )
        return Reply(f"Added {added} compartments in {where}.")
    return Reply(f"Location ready: {where}.")


def delete_item(manager, inv, item_name, owner, turn):
    """Require the next actual user message, never a model's confirmation flag."""
    if not turn:
        raise Problem("Deletion requires a live Assist conversation.")
    if key(turn.text) in ("no", "cancel", "stop", "never mind"):
        manager.pending_deletes.pop(owner, None)
        return Reply("Deletion cancelled. Nothing changed.")
    iid = inv.item_id(item_name)
    if not iid:
        raise Problem("No item matches that name.")
    item = inv.items[iid]
    phrase = f"Confirm delete {item['name']}"
    now = monotonic()
    pending = manager.pending_deletes
    for k, (_, _, expires) in list(pending.items()):
        if now >= expires:
            del pending[k]
    previous = pending.get(owner)
    if (
        previous
        and previous[0] == iid
        and previous[1] == turn.previous
        and key(turn.text) == key(phrase)
    ):
        del pending[owner]
        return Reply(f"Deleted {inv.delete('items', iid)} from the inventory.")
    if key(turn.text).startswith("confirm delete "):
        raise Problem("No matching deletion is pending. Please request deletion again.")
    pending[owner] = (iid, turn.current, now + CONFIRM_SECONDS)
    count = len(item["spots"])
    return Reply(
        f"This will delete {item['name']} from {'all ' if count > 1 else ''}{count} "
        f"location{'s' if count > 1 else ''}. To proceed, can you say '{phrase}'?",
        follow_up=True,
    )


def apply_change(manager, inv, action, args, owner, turn):
    """Apply a single authorised operation to an isolated draft."""
    if action == "create_location":
        return create_location(inv, args)
    if action == "set_quantity":
        return set_quantity(inv, args)
    if action == "delete":
        return delete_item(manager, inv, args["item"], owner, turn)

    if action == "store":
        request = Request(
            "add" if args.get("additional") else "store",
            name(args["item"]),
            destination=args["location"],
            qty=args.get("quantity"),
        )
    elif action == "move":
        mode = args["mode"]
        needs_destination = mode in ("move", "take")
        if needs_destination != ("location" in args):
            raise Problem(
                "Specify a destination for a move or take, and omit it for a return."
            )
        request = Request(
            mode,
            name(args["item"]),
            destination=args.get("location", ""),
            source=args.get("from_location", ""),
        )
    else:
        raise Problem("Unsupported inventory operation.")

    session = Session()
    lookup = manager.options.get("allow_lookup") is True
    if lookup and action == "move" and not inv.item_id(request.item):
        similar = inv.similar_items(request.item)
        if similar:
            return Reply(
                "Did you mean " + spoken(i["name"] for i in similar[:4]) + "?", True
            )
    if request.destination:
        # Resolve saved storage before the local dialogue can create a missing
        # place. Pass the ID as the session target so the name isn't parsed twice.
        try:
            session.target = inv.lookup_place(request.destination)
        except Ambiguous as err:
            return Reply(str(err) if lookup else "Which room and storage unit?", True)
        except Problem:
            if lookup and (matches := inv.suggest_places(request.destination)):
                return Reply("Did you mean " + spoken(matches) + "?", True)
            if manager.options.get("allow_locations") is not True:
                raise
        else:
            request.destination = ""
    reply = Dialogue(inv, session).run(request)
    if session.question == "move_add":
        options = (
            "Move it or add another location?"
            if manager.options.get("allow_move")
            else "Add another location?"
        )
        return Reply(f"That item is already recorded elsewhere. {options}", True)
    if session.question == "source" and not manager.options.get("allow_lookup"):
        return Reply("Which current location should I use?", True)
    return reply
