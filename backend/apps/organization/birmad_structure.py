"""Birmad Force organizational structure (Ciidanka Birmadka Booliiska). BIRMAD ONLY.

Everything is DATA in the existing tables (units, unit types) created through the existing placement rules, so it stays
configurable and can be restructured later with the normal tools.

    System HQ  "Birmad Command"
      BIRMAD-HQ     Birmad battalion command (Guuto)            branch command of the BIRMAD branch, type Guuto
        BIRMAD-HQ-OPS / -PERS   operations staff and personnel staff
        BIRMAD-U<n>   Company (Urur) n, led by a Captain (Taliye Urur)
          -STAFF -LOG -MED -FIN         company HQ offices: Military Staff, Logistics, Medical, Finance
          -H<1..2>   Platoon (Horin)
            -ADM -LOG -FIN              platoon offices: Military Administration, Logistics, Financial Administration
            -K<1..3>   Squad (Koox)
              -N<1..2>   Unit (Unug)     2 units per squad: 12 units per company

The names of the company structure are the wording supplied for Birmad. English labels are working translations; the
battalion staff names are working translations too and need confirming.
"""

BRANCH_CODE = "BIRMAD"
HQ_CODE = "BIRMAD-HQ"
DEFAULT_COMPANIES = 2
MAX_COMPANIES = 12  # a sanity ceiling for the command-line option, not a rule
PLATOONS, SQUADS, UNITS = 2, 3, 2  # fixed by the Birmad structure: exactly two platoons, three squads, two units

# code, Somali, English working label, tier, parent type
NEW_TYPES = [
    ("BN_STAFF", "Xafiiska Guutada", "Battalion staff office", 5, "GUUTO"),
    ("URUR_STAFF", "Xafiiska Guud ee Ciidanka", "General Military Headquarters Office (Military Staff)", 6, "URUR"),
    ("URUR_LOG", "Xafiiska Saadka", "Logistics Office", 6, "URUR"),
    ("URUR_MED", "Xafiiska Caafimaadka", "Medical Office", 6, "URUR"),
    ("URUR_FIN", "Xafiiska Maamulka Lacagta", "Financial Administration Office (Finance)", 6, "URUR"),
    ("HORIN_ADM", "Xafiiska Waaxda Ciidanka ee Horinta", "Platoon Military Administration Section", 7, "HORIN"),
    ("HORIN_LOG", "Xafiiska Waaxda Saadka", "Platoon Logistics Section", 7, "HORIN"),
    ("HORIN_FIN", "Xafiiska Waaxda Maamulka Lacagta", "Platoon Financial Administration Section", 7, "HORIN"),
]
BN_STAFF = [("OPS", "Xafiiska Howlgelinta", "Operations staff"), ("PERS", "Xafiiska Shaqaalaha", "Personnel staff")]
URUR_OFFICES = [("STAFF", "URUR_STAFF"), ("LOG", "URUR_LOG"), ("MED", "URUR_MED"), ("FIN", "URUR_FIN")]
HORIN_OFFICES = [("ADM", "HORIN_ADM"), ("LOG", "HORIN_LOG"), ("FIN", "HORIN_FIN")]
UNIT_NAMES = {1: ("Unugta Koowaad", "First Unit"), 2: ("Unugta Labaad", "Second Unit")}


def plan(companies=DEFAULT_COMPANIES):
    """The whole structure as an ordered list of (code, name_so, name_en, parent_code, type_code). Parents come first.
    Pure: no database. The Birmad battalion command itself is not in the list (it is placed under the system HQ)."""
    types = {c: (so, en) for c, so, en, _, _ in NEW_TYPES}
    rows = []
    for suffix, so, en in BN_STAFF:
        rows.append((f"{HQ_CODE}-{suffix}", so, en, HQ_CODE, "BN_STAFF"))
    for u in range(1, companies + 1):
        ucode, uso, uen = f"BIRMAD-U{u}", f"Ururka {u}aad", f"Company {u} (Urur {u})"
        rows.append((ucode, uso, uen, HQ_CODE, "URUR"))
        for suffix, tcode in URUR_OFFICES:
            rows.append((f"{ucode}-{suffix}", f"{types[tcode][0]} ({uso})", f"{types[tcode][1]}, {uen}", ucode, tcode))
        for h in range(1, PLATOONS + 1):
            hcode, hso, hen = f"{ucode}-H{h}", f"Horinta {h}aad ({uso})", f"Platoon {h} (Horin {h}), {uen}"
            rows.append((hcode, hso, hen, ucode, "HORIN"))
            for suffix, tcode in HORIN_OFFICES:
                rows.append((f"{hcode}-{suffix}", f"{types[tcode][0]} (Horinta {h}aad, {uso})",
                             f"{types[tcode][1]}, Platoon {h}, {uen}", hcode, tcode))
            for k in range(1, SQUADS + 1):
                kcode, kso, ken = f"{hcode}-K{k}", f"Kooxda {k}aad (Horinta {h}aad, {uso})", f"Squad {k} (Koox {k}), Platoon {h}, {uen}"
                rows.append((kcode, kso, ken, hcode, "KOOX"))
                for n in range(1, UNITS + 1):
                    nso, nen = UNIT_NAMES[n]
                    rows.append((f"{kcode}-N{n}", f"{nso} (Kooxda {k}aad, Horinta {h}aad, {uso})",
                                 f"{nen}, Squad {k}, Platoon {h}, {uen}", kcode, "UNUG"))
    return rows


def apply(OU, UnitType, ServiceBranch, dry_run=True, companies=DEFAULT_COMPANIES):
    """Return a list of (action, detail) lines. Writes only when dry_run is False. Additive and idempotent: it only creates what is
    missing, never renames or deletes, so raising `companies` later just adds more."""
    out = []
    branch = ServiceBranch.objects.filter(code=BRANCH_CODE).first()
    sys_hq = OU.objects.filter(level="headquarters").first()
    if branch is None or sys_hq is None:
        return [("blocked", "The Birmad branch or the system headquarters is missing; run seed_reference_data first.")]
    types = {t.code: t for t in UnitType.objects.all()}
    if any(t not in types for t in ("GUUTO", "URUR", "HORIN", "KOOX", "UNUG")):
        return [("blocked", "The organizational template is missing; run seed_reference_data first.")]
    for code, so, en, tier, parent in NEW_TYPES:
        if code not in types:
            out.append(("create_type", code))
            if not dry_run:
                types[code] = UnitType.objects.create(code=code, name_so=so, name_en=en, tier=tier, parent_type=types[parent])
    units = {u.code: u for u in OU.objects.filter(code__startswith="BIRMAD-")}
    hq = units.get(HQ_CODE)
    if hq is None:
        out.append(("create_unit", HQ_CODE))
        if not dry_run:
            hq = units[HQ_CODE] = OU.objects.create(
                code=HQ_CODE, name_so="Taliska Guutada Birmad", name_en="Birmad Battalion Command (Guuto)", level="branch_command",
                parent=sys_hq, branch=branch, unit_type=types["GUUTO"])
    for code, so, en, parent, tcode in plan(companies):
        if code in units:
            continue
        out.append(("create_unit", code))
        if not dry_run and units.get(parent) is not None:
            units[code] = OU.objects.create(code=code, name_so=so, name_en=en, level="unit", parent=units[parent], unit_type=types[tcode])
    return out
