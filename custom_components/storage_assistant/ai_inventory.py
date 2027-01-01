"""Operations for structured Assist tools. Never execute model-supplied commands."""

import re
from dataclasses import dataclass
from datetime import datetime
from time import monotonic

from .corrections import ALIAS_SECONDS, NO, YES, Correction, proposal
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
    previous_answer: str = ""


@dataclass(frozen=True)
class AliasOffer:
    correction: Correction
    question: str
    action: str
    args: dict
    area_id: str | None
    created: datetime
    expires: float


def offer_alias(manager, inv, owner, turn, area_id, action, args):
    """Use the user's transcription as evidence, never a proposed AI alias."""
    if not turn or action not in (
        "find",
        "contents",
        "locations",
        "store",
        "store_many",
        "move",
    ):
        return None
    correction = proposal(
        inv,
        action,
        item=args.get("item", ""),
        location=args.get("location", ""),
        transcript=turn.text,
    )
    if not correction:
        return None
    now = monotonic()
    for k, entry in list(manager.pending_aliases.items()):
        if entry.expires <= now:
            del manager.pending_aliases[k]
    question = correction.question(
        inv,
        args.get("mode", action),
        spoken(row["item"] for row in args["items"])
        if action == "store_many"
        else args.get("item", ""),
        args.get("location", ""),
        args.get("quantity"),
        args.get("tags"),
    )
    manager.pending_aliases[owner] = AliasOffer(
        correction, question, action, args, area_id, turn.current, now + ALIAS_SECONDS
    )
    return {
        "result": question,
        "ask_user": True,
        "confirm_alias": True,
        "changed": False,
    }


def lookup(inv, action, args):
    if action == "search_descriptions":
        return {"result": inv.search_descriptions(args["query"])}
    if action == "tagged":
        return {"result": inv.tagged(args["tag"])}
    if action == "low_stock":
        return {"result": inv.low_stock()}
    if action == "locations":
        return inv.location_info(args.get("location"))
    if action == "find":
        return {"result": inv.find(args["item"])}
    if action == "contents":
        return {"result": inv.contents(args["location"])}
    return {"result": inv.away()}


def _words(text):
    return re.findall(r"\w+", text.casefold())


async def confirm_alias(manager, owner, turn, area_id):
    """Consume one proposal, then save and resume only its original operation."""
    if not turn:
        raise Problem("Alias confirmation requires a live Assist conversation.")
    offer = manager.pending_aliases.get(owner)
    if not offer or offer.created == turn.current:
        raise Problem("No earlier correction is waiting for confirmation.")
    del manager.pending_aliases[owner]
    if (
        offer.created != turn.previous
        or offer.expires <= monotonic()
        or offer.area_id != area_id
        or _words(offer.question) != _words(turn.previous_answer)
    ):
        raise Problem(
            "That correction is no longer pending. Please repeat the request."
        )
    if key(turn.text) in NO:
        return {"result": "Cancelled. Nothing changed.", "changed": False}
    if key(turn.text) not in YES:
        raise Problem("The correction was not confirmed. Nothing changed.")
    permission = {
        "store": "allow_add",
        "store_many": "allow_add",
        "move": "allow_move",
    }.get(offer.action)
    if manager.options.get("allow_lookup") is not True or (
        permission and manager.options.get(permission) is not True
    ):
        raise Problem("The original operation is no longer enabled.")
    draft = manager.draft()
    inv = Inventory(draft, area_id)
    note = offer.correction.save(inv)
    if permission:
        # Alias learning never grants location creation or another write tool.
        if destination := offer.args.get("location"):
            inv.lookup_place(destination)
        reply = apply_change(manager, inv, offer.action, offer.args, owner, turn)
        if inv.places.keys() != manager.data["places"].keys():
            raise Problem("Choose an existing storage location.")
        result = {"result": reply.text, "ask_user": reply.follow_up}
    else:
        result = lookup(inv, offer.action, offer.args)
    result.update(result=note + " " + result["result"], changed=True, alias_saved=True)
    await manager.commit(draft, result["result"], owner)
    return result


def set_quantity(inv: Inventory, args):
    item = inv.item(args["item"])
    spots = inv.current_spots(item, args.get("location"))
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
    if action == "update_description":
        return Reply(
            inv.update_description(args["item"], args["operation"], args["description"])
        )
    if action == "update_tags":
        message, _ = inv.update_tags(args["item"], args["operation"], args["tags"])
        return Reply(message)
    if action == "set_quantity":
        return set_quantity(inv, args)
    if action == "delete":
        return delete_item(manager, inv, args["item"], owner, turn)

    if action == "store":
        if "description" in args:
            # Confirmation of an alias can resume a previously authorised request.
            if manager.options.get("allow_descriptions") is not True:
                raise Problem("Enable Change item descriptions first. Nothing changed.")
            if inv.item_id(args["item"]):
                raise Problem(
                    "This item already exists. Use update_description to edit it. Nothing changed."
                )
        request = Request(
            "add" if args.get("additional") else "store",
            name(args["item"]),
            destination=args["location"],
            qty=args.get("quantity"),
            consumable=args.get("consumable", False),
            tags=args.get("tags"),
        )
    elif action == "store_many":
        entries = []
        for row in args["items"]:
            mode = row.get("mode", "store")
            if mode == "move":
                if manager.options.get("allow_move") is not True:
                    raise Problem(
                        "Enable Move items in Storage Assistant first. Nothing changed."
                    )
                if "quantity" in row or "consumable" in row:
                    raise Problem("A move keeps the existing count and item type.")
            elif "from_location" in row:
                raise Problem("Use from_location only for a move.")
            entries.append(
                Request(
                    mode,
                    name(row["item"]),
                    source=row.get("from_location", ""),
                    qty=row.get("quantity"),
                    consumable=row.get("consumable", False),
                )
            )
        request = Request(
            "store", "", args["location"], tags=args.get("tags"), items=entries
        )
    elif action == "adjust_stock":
        item = inv.item(args["item"])
        if not item.get("consumable"):
            raise Problem(
                "Set the item type to Consumable and enter a starting count in Storage Assistant first."
            )
        request = Request(
            args["operation"],
            item["name"],
            source=args.get("location", ""),
            qty=args["quantity"],
        )
    elif action == "move":
        mode = args["mode"]
        if "tags" in args and mode != "move":
            raise Problem("Only a permanent move can include new tags.")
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
            tags=args.get("tags"),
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
    reply = Dialogue(
        inv, session, allow_tags=manager.options.get("allow_tags") is True
    ).run(request)
    if action == "store" and "description" in args and not reply.follow_up:
        note = inv.update_description(request.item, "set", args["description"])
        return Reply(f"{reply.text} {note}")
    subject = request.items[session.item_index].item if request.items else "That item"
    if session.question == "move_add":
        options = (
            "Move it or add another location?"
            if manager.options.get("allow_move")
            else "Add another location?"
        )
        return Reply(f"{subject} is already recorded elsewhere. {options}", True)
    if session.question == "source" and not manager.options.get("allow_lookup"):
        return Reply(
            f"Which current location should I use for {subject}?"
            if request.items
            else "Which current location should I use?",
            True,
        )
    return reply
