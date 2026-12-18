"""ScooterBrothers Fleet Packs (experimental): themed one-click callable vehicle packs.

Each pack references only models verified against garage.MODELS, garage.CALLABLE / CALLABLE_EXP,
and having a donor record so the game can deliver them via ScooterBrothers in a road-car slot.
"""

import garage
import garagedata

EXPERIMENTAL_NOTE = (
    "Experimental: aircraft-in-garage delivery was tested on PS5; one Xbox delivery crashed on load. "
    "Keep a backup of your save before applying."
)

_RAW_PACKS = (
    {
        "id": "air_force",
        "name": "Air Force",
        "tagline": "Fighter jet and combat/transport helicopters",
        "experimental": True,
        "widerCall": False,
        "models": (
            "b39b0ae6",  # P-996 LAZER
            "2f03547b",  # Buzzard
            "fcfcb68b",  # Cargobob
            "a09e15fd",  # Valkyrie
            "d4ae63d9",  # Sea Sparrow
        ),
    },
    {
        "id": "military",
        "name": "Military",
        "tagline": "Armored ground fleet (tank, APC, tactical trucks)",
        "experimental": True,
        "widerCall": False,
        "models": (
            "2ea68690",  # Rhino Tank
            "2189d250",  # APC
            "d80f4a44",  # '92 Patriot
            "45990315",  # Ridgway
        ),
    },
    {
        "id": "harbor",
        "name": "Harbor / Boats",
        "tagline": "Watercraft called via ScooterBrothers (wider experimental calls)",
        "experimental": True,
        "widerCall": True,
        "models": (
            "32e37f93",  # Airboat 09
            "b66ead61",  # Azure
            "c1ce1183",  # Marquis
            "4912da6a",  # '85 Hemming
            "b91f76b2",  # Inflatable Flamingo
        ),
    },
)


def _has_donor(mh):
    m = garage.MODELS.get(mh)
    if not m:
        return False
    if mh in garagedata.DONORS or m.get("donor"):
        return True
    try:
        return garage._donor(mh, False) is not None
    except Exception:
        pass
    try:
        import garagestock
        return garagestock.build(mh) is not None
    except Exception:
        return False


def list_packs():
    """Return verified Fleet Pack definitions with resolved vehicle labels and classes."""
    packs = []
    for raw in _RAW_PACKS:
        vehicles = []
        for hex_id in raw["models"]:
            mh = int(hex_id, 16)
            m = garage.MODELS.get(mh)
            if not m:
                continue
            callable_ok = mh in garage.CALLABLE or (raw["widerCall"] and mh in garage.CALLABLE_EXP)
            if not callable_ok or not _has_donor(mh):
                continue
            vehicles.append({
                "model": hex_id,
                "name": m.get("name", ""),
                "label": m.get("label") or m.get("name") or hex_id,
                "class": m.get("class", ""),
                "callableExp": mh not in garage.CALLABLE,
            })
        if vehicles:
            packs.append({
                "id": raw["id"],
                "name": raw["name"],
                "tagline": raw["tagline"],
                "experimental": True,
                "widerCall": raw["widerCall"],
                "note": EXPERIMENTAL_NOTE,
                "vehicles": vehicles,
            })
    return packs
