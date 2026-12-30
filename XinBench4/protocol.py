"""Pinned original tasks plus new engineering evaluations. No model calls."""

import importlib, json, os, hashlib, csv, datetime
from pathlib import Path
from functools import lru_cache
from native import BASE, STYLE, TOOL, MODES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "output/XinBench-4.0"
PRIV = ROOT / "private-xinbench/v4"
RUN = PRIV / "runs"
CHIP = ROOT / "output/Chip-Max-20261227"
MODELS = {
    "astra": "gpt-6.3-astra",
    "glm54": "glm-5.4",
    "deepseek": "deepseek-v4.1-flash",
    "kimi": "kimi-k3.1-pro",
    "opus": "claude-opus-5-6",
    "fable": "claude-fable-5-2",
}
SUITES = {
    "physical": "extensions.physical",
    "control": "extensions.control",
    "empirical": "extensions.empirical",
    "original": "original.adapter",
    "stress": "extensions.stress",
}
RULES = dict(
    version="4.0",
    models=MODELS,
    effort="max",
    seconds=1800,
    total_tokens=196608,
    output_tokens=65536,
    public_calls=6,
    retries=0,
    tools=TOOL,
    base=BASE,
    styles=STYLE,
    score="mean over versions per input, require all versions, no imputation",
    design="one independent attempt per model, input and mode. Original closed uses Chip-Max instructions. Each mode separately ranked only at full coverage. Zero-probe finals count in agent access arm, flagged separately.",
)


def now():
    return datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))
    ).isoformat(timespec="seconds")


def sha(data):
    return hashlib.sha256(
        data if isinstance(data, bytes) else data.encode()
    ).hexdigest()


def pack(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )


def read(p):
    return json.loads(p.read_text())


def put(path, d, first=False):
    path.parent.mkdir(exist_ok=True, parents=True)
    b = (pack(d) + "\n").encode()

    def write(f):
        f.write(b)
        f.flush()
        os.fsync(f.fileno())

    if first:
        with path.open("xb") as f:
            write(f)
    else:
        import tempfile

        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            write(f)
        os.replace(f.name, path)


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("ambiguous duplicate key")
    return d


def module(s):
    return importlib.import_module(SUITES[s])


def policy(s):
    m = module(s)
    p = Path(m.__file__)
    return dict(
        rules=RULES,
        suite=s,
        source=sha(p.read_bytes()),
        task_rows=[
            dict(id=t["id"], prompt=sha(t["prompt"]), lane=t["lane"]) for t in m.tasks()
        ],
        closed_instruction=getattr(m, "INSTRUCTION", BASE + " " + STYLE["closed"]),
    )


def freeze(s):
    d = policy(s)
    validate(d)
    p = HERE / "freeze" / f"{s}.json"
    if p.exists():
        if read(p)["contract"] != d:
            raise ValueError("contract changed " + s)
    else:
        prior = {
            t["prompt"]
            for f in p.parent.glob("*.json")
            for t in read(f)["contract"]["task_rows"]
        }
        if prior.intersection(t["prompt"] for t in d["task_rows"]):
            raise ValueError("prompt overlap")
        put(p, dict(at=now(), contract=d, sha256=sha(pack(d))), True)
    return read(p)


def validate(d):
    t = d["task_rows"]
    if (
        not t
        or len({x["prompt"] for x in t}) != len(t)
        or len({x["id"] for x in t}) != len(t)
    ):
        raise ValueError("duplicate")


@lru_cache(None)
def available(s):
    d = policy(s)
    f = read(HERE / "freeze" / f"{s}.json")
    if d != f["contract"] or f["sha256"] != sha(pack(d)):
        raise ValueError("contract mismatch " + s)
    return {t["id"]: t for t in module(s).tasks()}


def judge(s, id, text, public=False):
    if type(text) != str or not text.strip() or len(text) > 1500000:
        return {"pass": False, "feedback": "invalid submission"}
    if s != "original":
        try:
            json.loads(
                text,
                object_pairs_hook=unique,
                parse_constant=lambda v: (_ for _ in ()).throw(ValueError("numeric")),
            )
        except (ValueError, RecursionError):
            return {
                "pass": False,
                "feedback": "submit a single valid JSON object without duplicated keys",
            }
    try:
        r = module(s).grade(id, text, public)
        if r["pass"] not in (0, 0.5, 1, None):
            raise ValueError("bad grade")
        return r
    except Exception as e:
        return {
            "pass": None,
            "feedback": "verification unavailable",
            "cause": type(e).__name__,
        }


def old(v, h, mode):
    # The exported audit copy is a second no-resend boundary if private receipts move.
    snapshot = HERE / "do_not_resend.json"
    if snapshot.is_file() and [v, mode, h] in read(snapshot)["attempts"]:
        return {"status": "already_attempted", "pass": None}
    if mode != "closed":
        return None
    for r in read(HERE / "original/reuse.json"):
        if r["model"] == v and r["prompt"] == h and r["submitted"]:
            return r
    if any(
        r["model"] == v
        and r["prompt"] == h
        and r["generation"] in ("timeout", "incomplete", "no_receipt")
        for r in read(HERE / "original/past.json")["records"]
    ):
        return {"status": "legacy_hold", "pass": None}
    if v == "kimi" and any(
        r["prompt"] == h for r in read(HERE / "original/reuse.json")
    ):
        return {"status": "legacy_claim_no_resend", "pass": None}
    if any(
        r["model"] == v and r["prompt"] == h
        for r in read(HERE / "original/secondary.json")["rows"]
    ):
        return {"status": "previous_supplement", "pass": None}
    d = ROOT / "private-dram/chipmax-20261227" / v
    if any((d / (h + ext)).exists() for ext in [".request", ".response", ".grade"]):
        return {"status": "prior_ticket", "pass": None}
    if (CHIP / "requests.csv").is_file():
        with (CHIP / "requests.csv").open(encoding="utf-8-sig") as f:
            if any(r["model"] == v and r["prompt"] == h for r in csv.DictReader(f)):
                return {"status": "prior_ticket", "pass": None}
    return None


def folder(v, h, mode):
    return RUN / v / mode / h


def claim(v, s, id, mode, h):
    if old(v, h, mode) is not None:
        return None
    if v not in MODELS or mode not in MODES or s not in SUITES:
        raise ValueError("invalid model/mode/suite")
    if sha(available(s)[id]["prompt"]) != h:
        raise ValueError("prompt mismatch")
    d = folder(v, h, mode)
    d.parent.mkdir(parents=True, exist_ok=True)
    try:
        d.mkdir(mode=0o700)
    except FileExistsError:
        return None
    r = dict(
        id=id,
        model=v,
        requested=MODELS[v],
        effort="max",
        prompt=h,
        suite=s,
        mode=mode,
        freeze=read(HERE / "freeze" / f"{s}.json")["sha256"],
        started=now(),
        status="claimed",
        probes=[],
        calls=[],
    )
    put(d / "ticket.json", r, True)
    return r


if __name__ == "__main__":
    import sys

    for s in sys.argv[1:]:
        f = freeze(s)
        print(s, len(f["contract"]["task_rows"]), f["sha256"])
