"""Offline FAB-ION pilot only. No networking, model execution, main scores or downloads."""

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
from pathlib import Path
from statistics import median

# Repository v0.1.0, DOI 10.5281/zenodo.11084332. No command-line override.
MD5 = {
    "x_train.csv": "65a5a9478c601ec8ed91b8f63fb29aa6",
    "x_valid.csv": "7d73cc1c6137112bd0d7475946282e1f",
    "y_train.csv": "7f6d34ba8ffb7b3490184fa6e1badd4c",
    "y_valid.csv": "4a6a5175050b860239a12ac6b5710fa6",
}
LABELS = ("setup_result", "duration_interval", "duration")
CONTRACT = "XinBench-FAB-ION-pilot/1"
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / ".operator/ion"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def reject(_):
    raise ValueError("nonfinite JSON")


def read_json(path):
    return json.loads(
        path.read_bytes(), object_pairs_hook=unique, parse_constant=reject
    )


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def catalog(root):
    files = {}
    for name, expected in MD5.items():
        path = root / name
        if not path.is_file():
            raise ValueError("missing official source " + name)
        raw = path.read_bytes()
        require(
            hashlib.md5(raw).hexdigest() == expected,
            "catalog checksum mismatch " + name,
        )
        files[name] = raw
    return files


def decode(files, delimiter):
    require(delimiter in (",", ";", "\t"), "unsupported delimiter")
    tables, overview = {}, {}
    for name in MD5:
        data = files[name]
        rows = csv.reader(
            io.StringIO(data.decode("utf-8-sig"), newline=""),
            delimiter=delimiter,
            strict=True,
        )
        header = next(rows, [])
        values = list(rows)
        require(
            header and values and all(len(row) == len(header) for row in values),
            "ragged/empty " + name,
        )
        tables[name] = values
        overview[name] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "n": len(values),
            "header": header,
        }
    for axis in ("x", "y"):
        require(
            overview[axis + "_train.csv"]["header"]
            == overview[axis + "_valid.csv"]["header"],
            "split header drift",
        )
    for split in ("train", "valid"):
        require(
            len(tables[f"x_{split}.csv"]) == len(tables[f"y_{split}.csv"]),
            "misaligned row counts",
        )
    return tables, overview


def schema_stub(overview, delimiter):
    return {
        "x_header": overview["x_train.csv"]["header"],
        "y_header": overview["y_train.csv"]["header"],
        "delimiter": delimiter,
        "key_x": [],
        "key_y": [],
        "time_x": None,
        "equipment_x": [],
        "recipe_current_x": [],
        "recipe_next_x": [],
        "extra_x": [],
        "availability_review": "",
    }


def num(x, upper=1):
    require(
        type(x) in (int, float) and 0 <= x <= upper and math.isfinite(x),
        "invalid probability or seconds",
    )
    return x


def label(row, iy):
    fail, late, seconds = (float(row[i]) for i in iy)
    require(fail in (0, 1) and late in (0, 1), "nonbinary label")
    num(seconds, math.inf)
    require(late == (seconds > 360), "inconsistent 6-minute boundary")
    return int(fail), int(late), seconds


def projection(tables, overview, s):
    """Preserve CSV data-row order. Only allow explicitly reviewed, pre-decision X fields."""
    stub = schema_stub(overview, s["delimiter"])
    require(
        s.keys() == stub.keys()
        and all(s[k] == stub[k] for k in ("x_header", "y_header")),
        "schema drift",
    )
    require(
        type(s["availability_review"]) is str and s["availability_review"].strip(),
        "missing as-of review",
    )
    xh, yh = s["x_header"], s["y_header"]
    require(
        all(yh.count(k) == 1 for k in LABELS),
        "official label names absent or ambiguous",
    )
    iy = [yh.index(k) for k in LABELS]

    def indexes(k, header):
        cols = s[k]
        require(
            type(cols) is list
            and all(type(i) is int and 0 <= i < len(header) for i in cols),
            "invalid column " + k,
        )
        require(len(set(cols)) == len(cols), "duplicate columns")
        return cols

    kx, ky = indexes("key_x", xh), indexes("key_y", yh)
    require(len(kx) == len(ky) and not set(iy).intersection(ky), "bad identity columns")
    ti = s["time_x"]
    require(
        ti is None or (type(ti) is int and 0 <= ti < len(xh)), "bad timestamp column"
    )
    equipment, curr, nxt, extra = (
        indexes(k, xh)
        for k in ("equipment_x", "recipe_current_x", "recipe_next_x", "extra_x")
    )
    group = equipment + curr + nxt
    features = group + extra
    require(
        features and len(set(features)) == len(features),
        "empty or overlapping feature list",
    )
    require(
        not set(features).intersection(kx) and ti not in features,
        "audit fields used for prediction",
    )
    require(
        all(xh[i].strip().casefold() not in LABELS for i in features), "target leakage"
    )
    times, groups, y, exported, signatures, ids = {}, {}, {}, {}, {}, set()
    for split in ("train", "valid"):
        times[split], groups[split], y[split], exported[split], signatures[split] = (
            [],
            [],
            [],
            [],
            set(),
        )
        for x, raw_y in zip(
            tables[f"x_{split}.csv"], tables[f"y_{split}.csv"], strict=True
        ):
            if kx:
                a = tuple(x[i] for i in kx)
                require(
                    a == tuple(raw_y[i] for i in ky)
                    and all(item.strip() for item in a),
                    "X/y key mismatch",
                )
                require(a not in ids, "repeated event key within or across splits")
                ids.add(a)
            if ti is not None:
                times[split].append(dt.datetime.fromisoformat(x[ti]))
            require(all(x[i].strip() for i in group), "missing grouping value")
            groups[split].append(tuple(x[i] for i in group))
            y[split].append(label(raw_y, iy))
            fields = tuple(x[i] for i in features)
            exported[split].append(fields)
            signatures[split].add(digest(fields))
    reasons = []
    if not kx:
        reasons.append("row_alignment_unproven")
    if not equipment:
        reasons.append("equipment_missing")
    if not curr or not nxt:
        reasons.append("recipe_transition_missing")
    if ti is None:
        reasons.append("no_observation_time")
    elif max(times["train"]) >= min(times["valid"]):
        reasons.append("no_strict_time_split")
    overlap = len(signatures["train"] & signatures["valid"])
    if overlap:
        reasons.append("identical_X_profiles_to_review")
    if len(y["valid"]) < 10:
        reasons.append("review_capacity_zero")
    for j, name in enumerate(("failure", "prolonged")):
        if len({row[j] for row in y["valid"]}) != 2:
            reasons.append(name + "_single_class")
    metadata = {
        "protocol": CONTRACT,
        "official_score": None,
        "admitted": False,
        "contract_sha256": digest(
            [
                CONTRACT,
                overview,
                s,
                hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            ]
        ),
        "x_columns": features,
        "unresolved": reasons,
        "matching_X_profiles": overlap,
        "n_train": len(y["train"]),
        "n_valid": len(y["valid"]),
    }
    return metadata, groups, y, exported


def forecast(training):
    n = len(training)
    return (
        sum(r[0] for r in training) / n,
        sum(r[1] for r in training) / n,
        median(r[2] for r in training),
    )


def baselines(groups, training):
    pooled = forecast(training)
    by_group = {}
    for key, row in zip(groups["train"], training, strict=True):
        by_group.setdefault(key, []).append(row)
    fitted = {k: forecast(v) for k, v in by_group.items()}
    unseen = sum(k not in fitted for k in groups["valid"])
    return (
        [pooled] * len(groups["valid"]),
        [fitted.get(k, pooled) for k in groups["valid"]],
        unseen,
    )


def score(preds, truth):
    n = len(truth)
    require(len(preds) == n, "prediction count mismatch")
    k = n // 10
    selected = sorted(range(n), key=lambda i: (-preds[i][0], i))[:k]
    hits = sum(truth[i][0] for i in selected)
    nf = sum(y[0] for y in truth)
    result = {
        "n": n,
        "capacity": k,
        "n_fail": nf,
        "hits": hits,
        "misses": nf - hits,
        "false_alarms": k - hits,
        "failure_recall": hits / nf if nf and k else None,
        "n_prolonged": sum(y[1] for y in truth),
        "duration_mae_seconds": math.fsum(
            abs(y[2] - p[2]) / n for y, p in zip(truth, preds)
        ),
    }
    for j, name in enumerate(("failure", "prolonged")):
        bins = [[] for _ in range(10)]
        for y, p in zip(truth, preds):
            bins[min(int(p[j] * 10), 9)].append(p[j] - y[j])
        result[name + "_brier"] = (
            math.fsum((p[j] - y[j]) ** 2 for y, p in zip(truth, preds)) / n
        )
        result[name + "_ece10"] = math.fsum(abs(math.fsum(b)) for b in bins) / n
    return result


def parse_submission(obj, metadata):
    require(
        type(obj) is dict
        and set(obj) == {"contract_sha256", "predictions"}
        and obj["contract_sha256"] == metadata["contract_sha256"],
        "wrong prediction contract",
    )
    rows = obj["predictions"]
    require(
        type(rows) is list and len(rows) == metadata["n_valid"],
        "missing or extra predictions",
    )
    preds = []
    for i, row in enumerate(rows):
        require(
            type(row) is list and len(row) == 4 and type(row[0]) is int and row[0] == i,
            "wrong row id/order",
        )
        preds.append((num(row[1]), num(row[2]), num(row[3], math.inf)))
    return preds


def export(root, metadata, x, y_train):
    """Export only the reviewed X fields and training labels for a local pilot."""
    root.mkdir(mode=0o700, exist_ok=False)
    for split in ("train", "valid"):
        with (root / (split + ".csv")).open("x", encoding="utf-8", newline="") as f:
            out = csv.writer(f)
            out.writerow(
                [
                    "i",
                    *["x" + str(i) for i in metadata["x_columns"]],
                    *(LABELS if split == "train" else ()),
                ]
            )
            for i, fields in enumerate(x[split]):
                out.writerow([i, *fields, *(y_train[i] if split == "train" else ())])
    (root / "contract.txt").write_text(metadata["contract_sha256"] + "\n")


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=("inspect", "audit", "export", "score"))
    cli.add_argument("--raw", type=Path, default=RAW)
    cli.add_argument("--delimiter", default=",")
    cli.add_argument("--schema", type=Path)
    cli.add_argument("--submission", type=Path)
    cli.add_argument("--destination", type=Path)
    args = cli.parse_args()
    files = catalog(args.raw)
    if args.operation == "inspect":
        _, overview = decode(files, args.delimiter)
        result = {
            "files": overview,
            "schema_template": schema_stub(overview, args.delimiter),
        }
    else:
        require(args.schema, "provide --schema")
        s = read_json(args.schema)
        tables, overview = decode(files, s["delimiter"])
        result, groups, y, x = projection(tables, overview, s)
        if args.operation == "export":
            require(args.destination, "provide --destination")
            export(args.destination, result, x, y["train"])
        if args.operation == "score":
            require(args.submission, "provide --submission")
            preds = parse_submission(read_json(args.submission), result)
            pooled, grouped, misses = baselines(groups, y["train"])
            result["baseline_global"] = score(pooled, y["valid"])
            if all(s[k] for k in ("equipment_x", "recipe_current_x", "recipe_next_x")):
                result["baseline_equipment_transition"] = score(grouped, y["valid"])
                result["fallback_rows"] = misses
            result["pilot_metrics"] = score(preds, y["valid"])
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        OverflowError,
        OSError,
        csv.Error,
    ) as error:
        raise SystemExit("FAB-ION withheld: " + str(error))
