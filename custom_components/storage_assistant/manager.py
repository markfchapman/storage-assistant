"""Serialise changes, commit per utterance and isolate unfinished conversations."""

import asyncio
import logging
import time
from copy import deepcopy
from datetime import UTC, datetime

from .corrections import ALIAS_SECONDS, recover_learned_aliases
from .inventory import (
    MAX_COUNT,
    Inventory,
    Problem,
    blank,
    cell_label,
    item_tags,
    key,
    new_id,
    stock_total,
)
from .speech import Dialogue, Reply, Session

SESSION_SECONDS = 240
MAX_STOCK_POINTS = 5000


def track_stock(data, operation=None):
    """Record household totals in the same snapshot as the inventory.

    Series are immutable across revisions, including the snapshot used by Undo.
    Each point holds UTC milliseconds, the new count, and the reason for the change.
    """
    previous = data.get("stock_history", {})
    series = {}
    now = time.time_ns() // 1_000_000
    for iid, item in data["items"].items():
        if not item.get("consumable") or (total := stock_total(item)) is None:
            continue
        points = previous.get(iid)
        if not points:
            series[iid] = [[now, total, "start"]]
        elif points[-1][1] == total:
            series[iid] = points
        else:
            kind = operation[1] if operation and operation[0] is item else "adjust"
            point = [max(now, points[-1][0]), total, kind]
            if len(points) >= MAX_STOCK_POINTS:
                # The oldest retained count is an opening balance, never a delta.
                points = points[1 - MAX_STOCK_POINTS :]
                points[0] = [*points[0][:2], "start"]
            series[iid] = [*points, point]
    if series == previous:
        return False
    data["stock_history"] = series
    return True


def set_compartment_label(place, value):
    label = " ".join(value.split())
    if len(label) > 60:
        raise Problem("Use a compartment label of up to 60 characters.")
    if label:
        place["compartment_label"] = label
    else:
        place.pop("compartment_label", None)


def set_grid_types(inv, unit, labels):
    """Only change addressed children of this unit, even when other units share codes."""
    if unit not in inv.places or inv.places[unit].get("area_id"):
        raise Problem("Choose a storage unit.")
    remaining = dict(labels)
    for child in inv.places.values():
        if child["parent"] != unit:
            continue
        # Match the first address in the name or aliases, as in the panel.
        for title in (child["name"], *child["aliases"]):
            if code := cell_label(key(title)).upper():
                if code in labels:
                    if code not in remaining:
                        raise Problem(f"More than one compartment matches {code}.")
                    set_compartment_label(child, remaining.pop(code))
                break
    if remaining:
        raise Problem("A compartment type is outside the grid.")


def configure_stock(item, fields):
    """Keep ordinary records compatible and require complete counts for supplies."""
    if not fields.get("consumable", item.get("consumable", False)):
        for option in ("consumable", "unit", "minimum", "shopping", "notify"):
            item.pop(option, None)
        return
    minimum = fields.get("minimum", item.get("minimum", 0))
    if type(minimum) is not int or not 0 <= minimum <= MAX_COUNT:
        raise Problem("Choose a whole number from 0 to 999999999 for low stock.")
    unit = " ".join(fields.get("unit", item.get("unit", "")).split())
    if len(unit) > 30:
        raise Problem("Use a unit of up to 30 characters.")
    item.update(consumable=True, minimum=minimum, unit=unit)
    for flag in ("shopping", "notify"):
        item[flag] = fields.get(flag, item.get(flag)) is True


class Manager:
    def __init__(self, store, data, options=None):
        self.store = store
        self.data = data if data is not None else blank()
        if data is not None:
            recover_learned_aliases(Inventory(self.data))
        self.options = options or {}
        self.lock = asyncio.Lock()
        self.sessions = {}
        self.listeners = set()
        self.adjustments = {}
        self.pending_deletes = {}
        self.pending_aliases = {}
        self.undo = None

    def draft(self):
        """Copy editable data without copying years of read-only stock points."""
        history = self.data.get("stock_history", {})
        return deepcopy(self.data, {id(history): history})

    async def sync_areas(self, areas):
        """Keep system room changes outside the household's undo history."""
        async with self.lock:
            draft = {**self.data, "places": deepcopy(self.data["places"])}
            Inventory(draft).sync_areas(areas)
            if draft["places"] == self.data["places"]:
                return
            draft["revision"] += 1
            await self.store.async_save(draft)
            self.data = draft
            self.pending_deletes.clear()
            self.pending_aliases.clear()
            # Never restore removed or renamed rooms from an old snapshot.
            self.undo = None

    async def commit(self, new, text, owner, operation=None):
        track_stock(new, operation)
        now = datetime.now(UTC).isoformat(timespec="seconds")
        new["history"] = [{"at": now, "text": text}, *self.data["history"][:199]]
        new["revision"] = self.data["revision"] + 1
        await self.store.async_save(new)
        previous = self.data
        self.undo = (owner, previous, time.monotonic() + SESSION_SECONDS)
        self.data = new
        self.pending_deletes.clear()
        self.pending_aliases.clear()
        for listener in tuple(self.listeners):
            try:
                listener(previous["items"], new["items"])
            except Exception:
                logging.getLogger(__name__).exception(
                    "Failed to report inventory change"
                )

    async def command(self, raw, session_id, owner=None, area=None, area_id=None):
        owner = owner or session_id
        async with self.lock:
            now = time.monotonic()
            self.sessions = {
                sid: s for sid, s in self.sessions.items() if s.expires > now
            }
            s = deepcopy(self.sessions.get(session_id, Session()))
            # A correction belongs only to the immediate next utterance.
            if s.correction:
                self.sessions.pop(session_id, None)
                if s.correction_context != (owner, area_id):
                    return Reply("No correction is pending here.")
            if key(raw) in (
                "undo that",
                "undo last storage change",
                "undo storage",
                "undo",
            ):
                if not self.undo or self.undo[0] != owner or self.undo[2] < now:
                    return Reply("There's no recent storage change I can undo here.")
                await self.commit(
                    deepcopy(self.undo[1]), "Undid the last change.", owner
                )
                self.undo = None
                self.sessions.pop(session_id, None)
                return Reply("Undone.")
            if s.pending and s.revision != self.data["revision"]:
                self.sessions.pop(session_id, None)
                return Reply(
                    "The inventory changed. Please repeat the storage command."
                )
            if s.target and s.target not in self.data["places"]:
                self.sessions.pop(session_id, None)
                return Reply("That location was removed. Please restart tidying.")
            if s.revision != self.data["revision"]:
                s.last_at = ""
            draft = self.draft()
            dialogue = Dialogue(
                Inventory(draft, area_id),
                s,
                area,
                learn=self.options.get("allow_learn") is True,
                allow_tags=self.options.get("allow_tags") is True,
            )
            try:
                reply = dialogue.turn(raw)
            except Problem as err:
                # A rejected batch changes neither the inventory nor the pending question.
                old = self.sessions.get(session_id)
                pending = bool(old and (old.pending or old.tidy))
                return Reply(
                    str(err) + (" Try again or say cancel." if pending else ""), pending
                )
            if reply is None:
                return None
            if dialogue.changes:
                await self.commit(
                    draft,
                    " ".join(dialogue.changes),
                    owner,
                    dialogue.inv.stock_operation,
                )
            s.revision = self.data["revision"]
            s.correction_context = (owner, area_id) if s.correction else None
            s.expires = now + (ALIAS_SECONDS if s.correction else SESSION_SECONDS)
            if s.pending or s.tidy or s.last_item or s.stock_item:
                self.sessions[session_id] = s
            else:
                self.sessions.pop(session_id, None)
            return reply

    async def edit(self, command, fields, owner, revision):
        """Apply one panel edit to a snapshot. Reject edits to a stale view."""
        async with self.lock:
            if revision != self.data["revision"]:
                raise Problem("Inventory changed. Refresh before saving.")
            draft = self.draft()
            inv = Inventory(draft)
            kind = fields.get("kind")
            if kind not in ("places", "items"):
                raise Problem("Unknown record type.")
            identifier = fields.get("identifier")
            if "description" in fields and (kind != "items" or command != "save"):
                raise Problem("Descriptions can only be saved on items.")
            if "display_alias" in fields and (
                kind != "places" or command not in ("save", "add_alias", "edit_alias")
            ):
                raise Problem("Display aliases are only available for locations.")
            if command == "adjust_stock":
                # The Items page identifies a specific current batch, even without sensors.
                item = inv.items.get(identifier)
                if kind != "items" or not item or not item.get("consumable"):
                    raise Problem("Choose a consumable to use or restock.")
                spots = [s for s in item["spots"] if s["at"] == fields["location_id"]]
                if len(spots) != 1:
                    raise Problem("That location changed. Choose the item again.")
                message = inv.adjust_stock(item, spots[0], fields["operation"], 1)
            elif command == "add_alias":
                message = inv.edit_alias(kind, identifier, None, fields["alias"])
            elif (
                command == "edit_alias"
                and "display_alias" in fields
                and fields["alias"] == fields["name"]
            ):
                if fields["alias"] not in inv.places[identifier]["aliases"]:
                    raise Problem("That alias no longer exists. Refresh the inventory.")
                message = f"Updated display alias for {inv.path(identifier)}."
            elif command in ("edit_alias", "remove_alias"):
                message = inv.edit_alias(
                    kind,
                    identifier,
                    fields["alias"],
                    fields["name"] if command == "edit_alias" else None,
                )
            elif command == "delete" and kind == "places":
                message = inv.delete_location(
                    identifier, confirm_contents=fields.get("confirm_contents") is True
                )
            elif command == "delete":
                message = f"Removed {inv.delete(kind, identifier)}."
            elif command == "set_types":
                if kind != "places" or not fields.get("compartment_labels"):
                    raise Problem("Select compartments to update.")
                set_grid_types(inv, identifier, fields["compartment_labels"])
                message = (
                    f"Updated compartment types in {inv.places[identifier]['name']}."
                )
            elif command == "save":
                title = fields["name"]
                parent = fields.get("parent") or None
                created = not identifier
                labels = fields.get("compartment_labels")
                if labels and not (
                    created
                    and kind == "places"
                    and "rows" in fields
                    and "columns" in fields
                ):
                    raise Problem("Bulk labels require a new compartment grid.")
                if created:
                    if kind == "places":
                        identifier = inv.add_place(title, parent)
                    else:
                        identifier = new_id()
                        inv.items[identifier] = {"spots": []}
                inv.edit(
                    kind,
                    identifier,
                    title,
                    fields.get("aliases", []),
                    parent,
                    fields.get("photo"),
                )
                if kind == "items":
                    item = inv.items[identifier]
                    if "description" in fields:
                        # Older panels omit this field. Only an explicit blank clears it.
                        description = (
                            fields["description"].replace("\r\n", "\n").strip()
                        )
                        if len(description) > 1000:
                            raise Problem(
                                "Use up to 1,000 characters for the description."
                            )
                        if description:
                            item["description"] = description
                        else:
                            item.pop("description", None)
                    if "tags" in fields:
                        item["tags"] = item_tags(fields["tags"])
                    configure_stock(item, fields)
                    spots = fields["spots"]
                    used = set()
                    if not spots or len(spots) > 100:
                        raise Problem("Select between 1 and 100 locations.")
                    for spot in spots:
                        if item.get("consumable"):
                            if (
                                type(spot["qty"]) is not int
                                or not 0 <= spot["qty"] <= MAX_COUNT
                            ):
                                raise Problem(
                                    "Enter a whole count for every location, including zero for empty stock."
                                )
                        elif spot["qty"] is not None and (
                            type(spot["qty"]) is not int
                            or not 1 <= spot["qty"] <= MAX_COUNT
                        ):
                            raise Problem(
                                "Enter a positive whole number or leave the count empty."
                            )
                        ids = {spot["home"], spot["at"]}
                        if not ids <= inv.places.keys() or ids & used:
                            raise Problem(
                                "Choose a separate home and current location for each batch."
                            )
                        used.update(ids)
                    inv.items[identifier]["spots"] = spots
                else:
                    place = inv.places[identifier]
                    if "compartment_label" in fields:
                        set_compartment_label(place, fields["compartment_label"])
                    if "rows" in fields or "columns" in fields:
                        inv.add_grid(
                            identifier,
                            fields.get("rows", 0),
                            fields.get("columns", 0),
                            letters_across=fields.get("letters_across"),
                        )
                        if labels:
                            set_grid_types(inv, identifier, labels)
                    elif "letters_across" in fields and not place.get("area_id"):
                        place["letters_across"] = fields["letters_across"]
                message = f"{'Created' if created else 'Updated'} {title}."
            else:
                raise Problem("Unknown command.")
            if "display_alias" in fields:
                inv.set_display_alias(identifier, fields["display_alias"])
            await self.commit(draft, message, owner, inv.stock_operation)
            return message
