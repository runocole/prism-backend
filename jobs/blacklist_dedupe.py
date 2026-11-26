"""
jobs/blacklist_dedupe.py
─────────────────────────
One rule for "is this person already on the blacklist?", used when adding by
hand, when importing a list, and by "Remove duplicates".

Same person when ANY of these match:
  - phone (last 10 digits, so 0810… and +234810… are the same)
  - email (case-insensitive)
  - name (case, spacing and word order ignored: "Kayode Damilare" = "damilare  KAYODE")
    — unless both have a phone number and the numbers differ (two different people).

A duplicate is merged into the existing entry: blanks are filled in and a new
reason is added to the old one ("Imported from list; No show").
"""

import re

from .models import Blacklist


def phone_key(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else digits


def name_key(name: str) -> str:
    return " ".join(sorted(re.sub(r"[^\w\s]", " ", (name or "").lower()).split()))


def is_same(a: dict, b: dict) -> bool:
    pa, pb = phone_key(a.get("phone", "")), phone_key(b.get("phone", ""))
    if pa and pb and pa == pb:
        return True
    ea, eb = (a.get("email") or "").strip().lower(), (b.get("email") or "").strip().lower()
    if ea and eb and ea == eb:
        return True
    na, nb = name_key(a.get("name", "")), name_key(b.get("name", ""))
    return bool(na) and na == nb and not (pa and pb and pa != pb)


def _as_dict(e: Blacklist) -> dict:
    return {"name": e.name, "phone": e.phone, "email": e.email}


def find_existing(name: str, phone: str = "", email: str = "", entries=None) -> Blacklist | None:
    new = {"name": name, "phone": phone, "email": email}
    for e in (entries if entries is not None else Blacklist.objects.order_by("created_at", "id")):
        if is_same(_as_dict(e), new):
            return e
    return None


def merge_into(entry: Blacklist, *, phone="", email="", role="", reason="", save=True) -> Blacklist:
    if phone and not entry.phone:
        entry.phone = phone[:50]
    if email and not entry.email:
        entry.email = email[:254]
    if role and not entry.role:
        entry.role = role[:255]
    reason = (reason or "").strip()
    if reason and reason.lower() not in (entry.reason or "").lower():
        entry.reason = f"{entry.reason}; {reason}" if entry.reason else reason
    if save:
        entry.save(update_fields=["phone", "email", "role", "reason"])
    return entry


def remove_duplicates(apply: bool = True) -> list[tuple[Blacklist, list[Blacklist]]]:
    """Merge every duplicate into the oldest entry for that person. Returns [(kept, [removed…])]."""
    kept: list[Blacklist] = []
    groups: dict[int, list[Blacklist]] = {}
    for e in Blacklist.objects.order_by("created_at", "id"):
        match = find_existing(e.name, e.phone, e.email, entries=kept)
        if match:
            merge_into(match, phone=e.phone, email=e.email, role=e.role, reason=e.reason, save=False)
            groups.setdefault(match.pk, []).append(e)
        else:
            kept.append(e)
    result = [(k, groups[k.pk]) for k in kept if k.pk in groups]
    if apply:
        for k, dups in result:
            k.save(update_fields=["phone", "email", "role", "reason"])
            Blacklist.objects.filter(pk__in=[d.pk for d in dups]).delete()
    return result
