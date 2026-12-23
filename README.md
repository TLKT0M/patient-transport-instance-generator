# Patient transport: instance generator

This repository contains the instance generator (version `v4-2026-10-31`) of the computational study in the
accompanying article on dynamic patient transport in hospitals, together with all inputs that are needed to
regenerate every instance of the study: the benchmark instances, the tuning instances, and the instance variants.
The generated instances themselves are published in the instances repository.

A permanent archive with a DOI will be provided upon acceptance of the article; citation information
(`CITATION.cff`) will be added at the same time.

## The four repositories

The study is published in four repositories. All of them use the same relative paths, so their contents can be
combined in one root folder without conflicts (see "Common root" below). Files that occur in two repositories are
byte-identical: the 207 configurations under `data_v4/` and `seeds.csv` are also part of the instances repository,
and the ten runtime files of the generator (`generator/__init__.py` and the folders `generator/layout/`,
`generator/fleet/`, and `generator/manager/`) are also part of the algorithms repository.

| Repository | Content | Needs in addition (in the same root) |
|---|---|---|
| `patient-transport-instance-generator` (this one) | generator code, its input configurations, and the configurations of all instance sets | Python 3.12.4 and numpy 2.2.3; `analysis/v4_check_generator.py` also needs the instances (generate them first or copy them from the instances repository) |
| `patient-transport-instances` | all 1,998 instances and 207 configurations of the study | nothing |
| `patient-transport-algorithms` | methods, checking oracle, and runner that produced the ledgers | the instances; gurobipy 12.0.1 with a Gurobi license for the MIP methods; the ledgers of the material repository for the job lists of most blocks |
| `patient-transport-material` | ledgers of all published runs and further material on the results | see its README |

## Content

| Path | Content |
|---|---|
| `generator/v4.py` | generator v4, function `generate_instance(cfg, base_seed)` |
| `generator/build_v4.py` | builds the configurations and instances of the benchmark set and of the tuning set from the input configurations in `data/` |
| `generator/build_v4_variants.py` | builds the instance variants under `data_v4/variants/` from the benchmark instances and checks each variant against its base instance |
| `generator/layout/`, `generator/fleet/`, `generator/manager/` | classes for locations, vehicles, and requests; the algorithms repository uses them to read the instances |
| `generator/main.py` | earlier generator path; the v4 scripts use only its JSON encoder |
| `analysis/v4_check_generator.py` | checks the common random numbers, the reproducibility, and the separation of tuning and benchmark instances, and prints the distributions of the instance attributes |
| `data/experiment_<e>/config/config.json` | 96 input configurations of `build_v4.py` (read only) |
| `data_v4/.../config/config.json` | 207 configurations of all instance sets, as written by the build scripts |
| `seeds.csv` | base seed of each of the 1,998 instance files (`instance_file,base_seed`, paths relative to the root) |
| `requirements.txt`, `LICENSE` (MIT), `SHA256SUMS.txt` | Python packages, license, and SHA-256 checksums of all files |

## Usage

We used Python 3.12.4 and numpy 2.2.3. Create the environment in the root of this repository:

```
python3.12 -m venv venv
venv/bin/pip install -r requirements.txt
```

Regenerate all instances (each script needs a few seconds):

```
venv/bin/python generator/build_v4.py
venv/bin/python generator/build_v4_variants.py
venv/bin/python analysis/v4_check_generator.py
```

- `generator/build_v4.py` writes 99 configurations and 990 instances: `data_v4/experiment_<e>/` for the benchmark
  experiments 1 to 96 and `data_v4/tuning/experiment_<e>/` for the tuning experiments 25, 57, and 89, each with
  `config/config.json` and `instances/ex_<e>_instance_<i>.json` for i = 1, ..., 10. The script overwrites existing
  files in `data_v4/`; with `--only-configs`, it writes the configurations only.
- `generator/build_v4_variants.py` needs the benchmark instances from the first step. It first regenerates the 480
  base instances of the variants and compares them with the files, then writes the 108 configurations and 1,008
  instances under `data_v4/variants/` (only files that are missing or differ) and prints a summary in JSON.
- `analysis/v4_check_generator.py` writes nothing. With the published instances, it prints
  `CRN violations: none`, `reproducible: True`, and `Tuning != Benchmark: True`, followed by one line of
  distributions per hospital size.

All scripts find their files relative to their own location, so they can be started from any working directory.
To compare the result with the published instances, place the instances repository next to this one and check
the checksums (on Linux, use `sha256sum -c -` instead of `shasum -a 256 -c -`):

```
grep ' data_v4/' ../patient-transport-instances/SHA256SUMS.txt | shasum -a 256 -c -
```

With Python 3.12.4 and numpy 2.2.3, all 2,205 files are reproduced byte for byte. The generator draws its random
numbers with numpy (`default_rng`) and with Python's `random` module. Since numpy does not guarantee identical
random streams across versions (NEP 19), other versions may produce different instances.

A single instance can also be generated in memory, for example in Python started in the root of this repository:

```python
import json, sys
sys.path[:0] = [".", "generator"]   # generator/__init__.py imports "layout" directly
from generator.v4 import generate_instance
from generator.build_v4 import base_seed

cfg = json.load(open("data_v4/experiment_1/config/config.json"))
inst = generate_instance(cfg, base_seed(1, 2))           # base seed 1002
print(len(inst["requests"]), inst["meta"])
```

## Instance sets and experiment numbering

| Set | Folder | Experiments | Instance files | Distinct instances | Base seed of instance i |
|---|---|---|---:|---:|---|
| Benchmark | `data_v4/experiment_<e>/` | 1 to 96 | 960 | 240 | 1000 (s + 1) + i |
| Tuning | `data_v4/tuning/experiment_<e>/` | 25, 57, 89 | 30 | 30 | 500,000 + 1000 (s + 1) + i |
| Fewer qualified transporters (1/6 of the fleet) | `data_v4/variants/q1of6/experiment_<e>/` | 1, 3, ..., 95 | 480 | 240 | as in the benchmark set |
| More qualified transporters (1/2 of the fleet) | `data_v4/variants/q1of2/experiment_<e>/` | 1, 3, ..., 95 | 480 | 240 | as in the benchmark set |
| Complete information (all release times 0) | `data_v4/variants/full_info/experiment_<e>/` | 1, 9, 17, ..., 89 | 48 (i = 1, ..., 4) | 48 | as in the benchmark set |

Experiment e = 32 s + o has the hospital size s = 0, 1, 2 (small, medium, large; qualified transporters +
transporters 2 + 4, 4 + 8, and 6 + 12) and the offset o = 1, ..., 32. With o - 1 = 16 a + 8 b + 4 c + 2 d + f, the
digits a to f select the levels of the other five factors (first level for 0, second level for 1):

| Digit | Factor | Levels | Field in the configuration |
|---|---|---|---|
| a | load (requests per staff member) | 3, 5 | `requests.requests_per_staff` |
| b | share of short time windows | 0.2, 0.8 | `requests.timewindow.time_window_ratio` |
| c | share of ad-hoc requests | 0.8, 0.2 | `requests.release_time.release_time_distribution` |
| d | qualified-capacity penalty (z3) | on, off | `experiment_settings.with_nurse_penalty` |
| f | harmonious fairness term (z4) | on, off | `experiment_settings.with_fairness` |

**Twins.** All 32 experiments of a hospital size share the ten base seeds of instance i. The generator does not read
the two objective switches d and f, so the four experiments o, o + 1, o + 2, and o + 3 with o = 1, 5, 9, ..., 29
contain byte-identical instance files: the 960 benchmark files contain 240 distinct instances, and in the two
scarcity variants, which use only the configurations with fairness on, the experiments o and o + 2 are identical.
We keep every file under its own path because the job specifications and ledgers refer to these paths. Each random
component of an instance draws from its own stream; the load is coupled by Poisson thinning (the requests at load 3
are a subset of those at load 5), and the time window and urgency classes are coupled by common random numbers. Any
two instances of a hospital size with the same base seed thus differ only in the factors in which their
experiments differ.

## Data strings in German and field names

The configurations contain two German data strings. We left them unchanged so that the files stay byte-identical
with the inputs of the published runs:

| Field | Configurations | Text | Meaning |
|---|---:|---|---|
| `generator_v4.source` | 207 | `Fröhlich von Elmbach et al. 2019 (elmbach_2019a): Gewicht U(30,150), Turn U(100,200), Transportmittel 55/32,5/12,5` | source of the distributions: patient weight U(30, 150) kg, turn factor U(100, 200), transport modes bed, wheelchair, and walking 55/32.5/12.5 % |
| `variant_v5.note` | 96 | `nur Typ einzelner Personen geaendert (Pruefung 0e)` | only the type of individual staff members changed (check 0e) |
| `variant_v5.note` | 12 | `alle Freigabezeiten 0 (Pruefung 0c)` | all release times 0 (check 0c) |

Checks 0e and 0c are the comparisons `compare_scarcity` and `compare_full_info` in
`generator/build_v4_variants.py`. The hospital sizes carry the German labels `klein`, `mittel`, and `gross` (small,
medium, large), for example in `SIZES` of `generator/build_v4.py` and in the output of
`analysis/v4_check_generator.py`.

Some field names differ from the terms of the article. The skill level of qualified transporters is called `nurse`
(skill level 2, `transporter` is level 1), and prospective requests carry the value `perspective` in the field
`release_time_mode` (in the configurations, `perspective` is a key under `requests.release_time`).
`experiment_settings.transporter_distribution` names the time window class with the share 0.2, and
`experiment_settings.adhoc_time_name` names the urgency class with the share 0.8; neither field gives the factor
level. In the instance files, `origin` and `destination` are the pickup and delivery locations, `origin_start` is
the earliest pickup time, `destination_end` the latest desired delivery time, and `layout.distances` the travel
times in minutes (Manhattan distance of the coordinates times 0.2, rounded up). Online Resource 1 of the article
describes the generator and its configuration options in detail.

## Tested environment

Tested on macOS (Apple M2 Max), Python 3.12.4, numpy 2.2.3. The generator uses no platform-specific tools.

## License

MIT, see `LICENSE`. The 207 configurations under `data_v4/` and `seeds.csv` are also published, byte-identical,
under CC BY 4.0 in the instances repository.
