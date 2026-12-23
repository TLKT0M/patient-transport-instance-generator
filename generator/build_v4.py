"""Builds the v4 configs and instances under data_v4/.

Usage (project root):  python3 generator/build_v4.py [--only-configs]
- Benchmark: data_v4/experiment_<e>/{config/config.json, instances/ex_<e>_instance_<i>.json}, e = 1..96, i = 1..10
- Tuning:    data_v4/tuning/experiment_<e>/..., e in TUNING_EXPERIMENTS, separate seed range
The old data under data/ are only read, never modified (ledgers of earlier experiment rounds refer to them).
"""
import copy
import json
import os
import sys

# generator/__init__.py imports "layout" directly, so both folders are put on the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generator.main import CustomJSONEncoder
from generator.v4 import generate_instance

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = ["klein", "mittel", "gross"]                  # small/medium/large hospital: Exp. 1-32, 33-64, 65-96
K = [0.5, 1.0, 1.5]                                   # house factor k (qualified transporters 2/4/6), partner hospital = "mittel"
LOCATIONS = [                                         # ward/ot/dia/hub, dia at least 1, 1.5 rounded up
    {"ward": 3, "ot": 1, "dia": 1, "hub": 1},
    {"ward": 6, "ot": 2, "dia": 1, "hub": 2},
    {"ward": 9, "ot": 3, "dia": 2, "hub": 3},
]
XY_MAX = [35, 50, 61]                                 # 50 * sqrt(k), integer
INSTANCES = 10
TUNING_EXPERIMENTS = [25, 57, 89]
SEED_BENCHMARK = 0                                    # base seed = range + 1000 * (size + 1) + instance
SEED_TUNING = 500_000


def size_index(e):
    return (e - 1) // 32


def base_seed(e, i, tuning=False):
    return (SEED_TUNING if tuning else SEED_BENCHMARK) + 1000 * (size_index(e) + 1) + i


def v4_config(old):
    cfg = copy.deepcopy(old)
    # derive the size from the fleet (2/4/6 qualified transporters), not from the number, as a cross-check
    nurses = cfg["fleet"]["vehicletypes"]["0"]["count"]
    s = {2: 0, 4: 1, 6: 2}[nurses]
    cfg["layout"] = {
        "dimensions": {"x": {"min": 0, "max": XY_MAX[s]}, "y": {"min": 0, "max": XY_MAX[s]}, "z": {"min": 0, "max": 10}},
        "location_distribution": dict(LOCATIONS[s]),
    }
    req = cfg["requests"]
    req["ergonomic_burden"].pop("gender_weights", None)
    req["ergonomic_burden"].pop("turn_factors", None)
    req["ergonomic_burden_distribution"]["transport_weights_distribution"] = {"bed": 0.55, "wheelchair": 0.325, "walk": 0.125}
    cfg["generator_v4"] = {
        "superset_requests_per_staff": 5,
        "patient_weight_uniform_kg": [30, 150],
        "turn_factor_uniform": [100, 200],
        "house_factor_k": K[s],
        "source": "Fröhlich von Elmbach et al. 2019 (elmbach_2019a): Gewicht U(30,150), Turn U(100,200), Transportmittel 55/32,5/12,5",
    }
    es = cfg["experiment_settings"]
    es["with_nurse_penalty"] = bool(es.pop("with_cost_factor"))
    # only for formulation A (old code, wage weighting always on); the current code does not read this field
    es["with_cost_factor"] = True
    return cfg, s


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, cls=CustomJSONEncoder, ensure_ascii=False)


def build(only_configs=False):
    for tuning in (False, True):
        exps = TUNING_EXPERIMENTS if tuning else range(1, 97)
        root = os.path.join(BASE, "data_v4", "tuning") if tuning else os.path.join(BASE, "data_v4")
        for e in exps:
            with open(os.path.join(BASE, "data", f"experiment_{e}", "config", "config.json")) as f:
                cfg, s = v4_config(json.load(f))
            if s != size_index(e):
                raise ValueError(f"Exp. {e}: fleet does not match the hospital size")
            write(os.path.join(root, f"experiment_{e}", "config", "config.json"), cfg)
            if only_configs:
                continue
            for i in range(1, INSTANCES + 1):
                inst = generate_instance(cfg, base_seed(e, i, tuning))
                write(os.path.join(root, f"experiment_{e}", "instances", f"ex_{e}_instance_{i}.json"), inst)
        print("done:", "Tuning" if tuning else "Benchmark")


if __name__ == "__main__":
    build(only_configs="--only-configs" in sys.argv)
