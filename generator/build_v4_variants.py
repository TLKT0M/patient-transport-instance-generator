"""Instance variants for the trade-off grid under
data_v4/variants/<variant>/experiment_<e>/{config/config.json, instances/ex_<e>_instance_<i>.json}.

  q1of6, q1of2  Scarcity of qualified transporters: share of qualified transporters (skill level 2) in the fleet 1/6
                or 1/2 instead of 1/3 as in the partner hospital (qualified/other staff members: small 1/5 or 3/3
                instead of 2/4, medium 2/10 or 6/6 instead of 4/8, large 3/15 or 9/9 instead of 6/12). Same generator
                (generator/v4.py) and same base seeds as data_v4: the fleet is built type by type, the hubs depend only
                on the vehicle index (cyclic or from the fleet stream), and the arrivals depend only on the fleet size.
                Therefore only the type of individual staff members changes (qualification, plus the fields cost and
                capacity of the type, which model v4 does not read).
                Check 0e: every variant is compared automatically with the base instance; any other difference aborts.
                Generated for all configs with fairness on (offsets 1, 3, ..., 31 per hospital size, qualified-capacity
                penalty on and off) x 10 seeds.
  full_info     complete information (value of information): the 48 instances of block TO (Exp. +1/+9/+17/+25,
                seeds 1-4) with all release times 0, otherwise identical (check 0c, also automatic).

Beforehand, every base instance is regenerated with the generator and compared with the file in data_v4 (generator
unchanged since version v4-2026-10-31). Existing variant files are only written if they are missing or differ.

Usage (project root):  python3 generator/build_v4_variants.py
"""
import copy
import json
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generator.build_v4 import BASE, INSTANCES, base_seed, write  # noqa: E402
from generator.main import CustomJSONEncoder  # noqa: E402
from generator.v4 import generate_instance  # noqa: E402

ROOT = os.path.join(BASE, "data_v4", "variants")
SHARES = {"q1of6": (1, 6), "q1of2": (1, 2)}
FLEET_TYPE_FIELDS = {"type", "skill", "cost", "capacity"}      # fields that depend on the vehicle type
FAIR_OFFSETS = list(range(1, 32, 2))                           # fairness on (penalty on: 1, 5, ...; penalty off: 3, 7, ...)
TO_OFFSETS, TO_SEEDS = [1, 9, 17, 25], [1, 2, 3, 4]


def _load(path):
    with open(path) as f:
        return json.load(f)


def base_paths(e, i):
    d = os.path.join(BASE, "data_v4", f"experiment_{e}")
    return os.path.join(d, "config", "config.json"), os.path.join(d, "instances", f"ex_{e}_instance_{i}.json")


def variant_paths(variant, e, i=None):
    d = os.path.join(ROOT, variant, f"experiment_{e}")
    cp = os.path.join(d, "config", "config.json")
    return cp if i is None else (cp, os.path.join(d, "instances", f"ex_{e}_instance_{i}.json"))


def _plain(obj):
    """Convert to plain JSON types, as when writing (CustomJSONEncoder)."""
    return json.loads(json.dumps(obj, cls=CustomJSONEncoder))


def _write_if_changed(path, obj):
    if os.path.exists(path) and _load(path) == _plain(obj):
        return False
    write(path, obj)
    return True


def scarcity_config(cfg, variant):
    num, den = SHARES[variant]
    vt = cfg["fleet"]["vehicletypes"]
    n = vt["0"]["count"] + vt["1"]["count"]
    if (n * num) % den:
        raise ValueError(f"fleet {n} not divisible by {den}")
    q = n * num // den
    out = copy.deepcopy(cfg)
    out["fleet"]["vehicletypes"]["0"]["count"] = q
    out["fleet"]["vehicletypes"]["1"]["count"] = n - q
    out["experiment_settings"]["qualified_share"] = f"{num}/{den}"
    out["variant_v5"] = {"variant": variant, "qualified": q, "fleet": n,
                         "base_qualified": vt["0"]["count"], "note": "nur Typ einzelner Personen geaendert (Pruefung 0e)"}
    return out, q


def compare_scarcity(base, var, q_base, q_var):
    """Check 0e: everything equal except the type fields of the vehicles with an index between q_var and q_base."""
    for key in ("layout", "requests", "meta"):
        if base[key] != var[key]:
            raise AssertionError(f"{key} differs")
    if len(base["fleet"]) != len(var["fleet"]):
        raise AssertionError("fleet size differs")
    lo, hi = min(q_base, q_var), max(q_base, q_var)
    changed = []
    for idx, (a, b) in enumerate(zip(base["fleet"], var["fleet"])):
        diff = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if not diff:
            continue
        if not diff <= FLEET_TYPE_FIELDS or not (lo <= idx < hi):
            raise AssertionError(f"vehicle {idx}: unexpected difference {sorted(diff)}")
        changed.append(idx)
    if changed != list(range(lo, hi)):
        raise AssertionError(f"changed vehicles {changed}, expected {list(range(lo, hi))}")
    want = "nurse" if q_var > q_base else "transporter"
    if any(var["fleet"][idx]["skill"] != want for idx in changed):
        raise AssertionError("wrong qualification of the changed vehicles")
    return changed


def full_info_instance(inst):
    out = copy.deepcopy(inst)
    for r in out["requests"]:
        r["release_time"] = 0
    out["meta"] = dict(out["meta"], variant_v5="full_info")
    return out


def compare_full_info(base, var):
    """Check 0c: only the release_time of the requests (and the note in meta) differs."""
    if base["layout"] != var["layout"] or base["fleet"] != var["fleet"]:
        raise AssertionError("layout/fleet differs")
    if len(base["requests"]) != len(var["requests"]):
        raise AssertionError("number of requests differs")
    for a, b in zip(base["requests"], var["requests"]):
        diff = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if not diff <= {"release_time"} or b["release_time"] != 0:
            raise AssertionError(f"request {a['id']}: difference {sorted(diff)}")
    if {k: v for k, v in var["meta"].items() if k != "variant_v5"} != base["meta"]:
        raise AssertionError("meta differs")


def build():
    stats = {"base_checked": 0, "written": 0, "unchanged": 0, "changed_vehicles": {}}
    for size in range(3):
        for off in FAIR_OFFSETS:
            e = 32 * size + off
            cp, _ = base_paths(e, 1)
            cfg = _load(cp)
            q_base = cfg["fleet"]["vehicletypes"]["0"]["count"]
            for variant in SHARES:
                vcfg, q = scarcity_config(cfg, variant)
                vcp = variant_paths(variant, e)
                stats["written" if _write_if_changed(vcp, vcfg) else "unchanged"] += 1
                for i in range(1, INSTANCES + 1):
                    _, ip = base_paths(e, i)
                    base = _load(ip)
                    if variant == "q1of6":           # regenerate the base instance once per instance and compare
                        regen = _plain(generate_instance(cfg, base_seed(e, i)))
                        if regen != base:
                            raise AssertionError(f"base instance {ip} cannot be reproduced")
                        stats["base_checked"] += 1
                    var = _plain(generate_instance(vcfg, base_seed(e, i)))
                    changed = compare_scarcity(base, var, q_base, q)
                    stats["changed_vehicles"][f"{variant}/{['klein', 'mittel', 'gross'][size]}"] = changed
                    _, vip = variant_paths(variant, e, i)
                    stats["written" if _write_if_changed(vip, var) else "unchanged"] += 1
    for size in range(3):
        for off in TO_OFFSETS:
            e = 32 * size + off
            cp, _ = base_paths(e, 1)
            cfg = copy.deepcopy(_load(cp))
            cfg["variant_v5"] = {"variant": "full_info", "note": "alle Freigabezeiten 0 (Pruefung 0c)"}
            stats["written" if _write_if_changed(variant_paths("full_info", e), cfg) else "unchanged"] += 1
            for i in TO_SEEDS:
                _, ip = base_paths(e, i)
                base = _load(ip)
                var = full_info_instance(base)
                compare_full_info(base, var)
                _, vip = variant_paths("full_info", e, i)
                stats["written" if _write_if_changed(vip, var) else "unchanged"] += 1
    return stats


if __name__ == "__main__":
    s = build()
    print(json.dumps(s, indent=1))
