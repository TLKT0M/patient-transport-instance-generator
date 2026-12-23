"""Instance generator v4.

Differences from the old path (generator/main.py):
- Fixed seeds and common random numbers: one base seed per (hospital size, instance) applies to all
  32 configurations of a hospital size. Each random component draws from its own stream
  (SeedSequence with one spawn_key per component), so that a factor does not shift the draws of other components.
- Load factor coupled via Poisson thinning: the arrival process of the highest load is generated
  (superset_requests_per_staff); a configuration with a lower load keeps each request with probability
  requests_per_staff / superset_requests_per_staff. The kept requests have the same attributes.
- Lead time class and time window class coupled via common uniform random numbers u (class = u < share);
  the lengths of both classes are drawn per request from separate streams.
- Integer patient weight U(30, 150) kg and integer turn factor U(100, 200) as in
  Fröhlich von Elmbach et al. (2019); the gender is drawn but does not affect the weight.
Output format as in generator/main.py (layout, fleet, requests) plus a "meta" block.
"""
import random

import numpy as np

from generator.fleet.fleet import Fleet
from generator.layout.layout import Layout
from generator.manager.request import Request

GENERATOR_VERSION = "v4-2026-10-31"
# fixed number per component; never reorder (otherwise all streams change)
STREAMS = {
    "layout": 1, "fleet": 2, "arrivals": 3, "thinning": 4, "routes": 5, "isolation": 6, "priority": 7,
    "equipment": 8, "skill": 9, "gender": 10, "transport_mode": 11, "weight": 12, "turn": 13,
    "lead_class": 14, "lead_adhoc": 15, "lead_perspective": 16, "tw_class": 17, "tw_short": 18, "tw_wide": 19,
}


def stream(base_seed, name):
    return np.random.default_rng(np.random.SeedSequence(entropy=int(base_seed), spawn_key=(STREAMS[name],)))


def _python_seed(base_seed, name):
    return int(stream(base_seed, name).integers(0, 2**31 - 1))


def _categorical(u, keys, probs):
    """Inverse distribution function: the same u gives the same (or a monotonically coupled) category."""
    cum = np.cumsum(probs)
    idx = int(np.searchsorted(cum, u, side="right"))
    return keys[min(idx, len(keys) - 1)]


def generate_instance(cfg, base_seed):
    lay_cfg, fleet_cfg, req_cfg = cfg["layout"], cfg["fleet"], cfg["requests"]
    gen_cfg = cfg["generator_v4"]

    # Layout and fleet: existing code, Python random seeded separately for each component
    random.seed(_python_seed(base_seed, "layout"))
    layout = Layout()
    layout.generate_locations(config=lay_cfg)
    random.seed(_python_seed(base_seed, "fleet"))
    fleet = Fleet(layout=layout)
    fleet.generate_fleet(config=fleet_cfg)

    # Arrival process of the highest load, Poisson minute by minute
    period = req_cfg["time_horizon"]["period"]
    total_time = int(period.get("count", 1) * period.get("length", 60))
    n_staff = len(fleet.vehicles)
    rps, rps_super = float(req_cfg["requests_per_staff"]), float(gen_cfg["superset_requests_per_staff"])
    if rps > rps_super:
        raise ValueError("requests_per_staff > superset_requests_per_staff")
    per_minute = stream(base_seed, "arrivals").poisson(rps_super * n_staff / total_time, total_time)
    minutes = np.repeat(np.arange(total_time), per_minute)
    n = len(minutes)
    keep = stream(base_seed, "thinning").random(n) < rps / rps_super

    # Attributes of every request of the superset, each component from its own stream
    routes = [(a.id, b.id) for a in layout._locations for b in layout._locations]
    freq = req_cfg["frequency"]["summary"]
    w = np.array([freq[a.type][b.type] for a in layout._locations for b in layout._locations], dtype=float)
    route_idx = stream(base_seed, "routes").choice(len(routes), size=n, p=w / w.sum())

    iso = req_cfg.get("isolation_distribution", {"0": 1, "1": 0})
    iso_flag = stream(base_seed, "isolation").random(n) < float(iso.get("1", 0))
    pr = req_cfg.get("priority_distribution", {"0": 1})
    u_prio = stream(base_seed, "priority").random(n)
    # The old generator did not read the nested equipment_distribution and used 1/3 for each equipment type.
    eq = req_cfg["ergonomic_burden_distribution"]["equipment_distribution"]
    eq_keys = list(eq.keys())
    u_eq = stream(base_seed, "equipment").random((n, len(eq_keys)))
    sk = req_cfg["skill_distribution"]
    u_skill = stream(base_seed, "skill").random(n)

    ebd = req_cfg["ergonomic_burden_distribution"]
    gd, tmd = ebd["gender_distribution"], ebd["transport_weights_distribution"]
    u_gender = stream(base_seed, "gender").random(n)
    u_mode = stream(base_seed, "transport_mode").random(n)
    wlo, whi = gen_cfg["patient_weight_uniform_kg"]
    tlo, thi = gen_cfg["turn_factor_uniform"]
    weight = stream(base_seed, "weight").integers(wlo, whi + 1, n)
    turn = stream(base_seed, "turn").integers(tlo, thi + 1, n)

    rt = req_cfg["release_time"]
    u_lead = stream(base_seed, "lead_class").random(n)
    lead_adhoc = stream(base_seed, "lead_adhoc").integers(rt["adhoc"]["min"], rt["adhoc"]["max"] + 1, n)
    lead_persp = stream(base_seed, "lead_perspective").integers(rt["perspective"]["min"], rt["perspective"]["max"] + 1, n)
    tw = req_cfg["timewindow"]
    u_tw = stream(base_seed, "tw_class").random(n)
    slack_short = stream(base_seed, "tw_short").integers(tw["short"]["min"], tw["short"]["max"] + 1, n)
    slack_wide = stream(base_seed, "tw_wide").integers(tw["wide"]["min"], tw["wide"]["max"] + 1, n)

    p_adhoc = float(rt["release_time_distribution"]["adhoc"])
    p_short = float(tw["time_window_ratio"]["short"])
    requests = []
    for k in range(n):
        if not keep[k]:
            continue
        o_id, d_id = routes[route_idx[k]]
        adhoc = u_lead[k] < p_adhoc
        short = u_tw[k] < p_short
        release = int(minutes[k])
        origin_start = release + int(lead_adhoc[k] if adhoc else lead_persp[k])
        slack = int(slack_short[k] if short else slack_wide[k])
        requests.append(Request(
            id=len(requests),
            origin=layout._locations[o_id],
            destination=layout._locations[d_id],
            origin_start=origin_start,
            destination_end=origin_start + layout.distances[o_id][d_id] + slack,
            time_window_mode="short" if short else "wide",
            isolated=bool(iso_flag[k]),
            priority=_categorical(u_prio[k], list(pr.keys()), [pr[x] for x in pr]),
            skill=_categorical(u_skill[k], list(sk.keys()), [sk[x] for x in sk]),
            equipment=[e for j, e in enumerate(eq_keys) if u_eq[k, j] < float(eq[e])],
            request_day=0,
            release_time=release,
            release_time_mode="adhoc" if adhoc else "perspective",
            gender=_categorical(u_gender[k], list(gd.keys()), [gd[x] for x in gd]),
            weight=float(weight[k]),
            transport_weights=_categorical(u_mode[k], list(tmd.keys()), [tmd[x] for x in tmd]),
            turn_factor=int(turn[k]),
        ))

    return {
        "layout": layout.to_dict(),
        "fleet": [v.to_dict() for v in fleet.vehicles],
        "requests": [r.to_dict() for r in requests],
        "meta": {"generator": GENERATOR_VERSION, "base_seed": int(base_seed),
                 "superset_requests_per_staff": rps_super, "superset_size": int(n)},
    }
