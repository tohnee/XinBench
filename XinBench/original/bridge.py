"""Read-only access to the sibling's immutable upstream inputs. Never use old submissions."""

import csv, hashlib, json, os, sys, tomllib
from pathlib import Path

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
DB = ROOT / "dram-bench"
V = DB / "vault"
IC = V / "v3/icdata"
INPUT = ROOT / "output/Memory-Landscape-20261229/tasks.csv"
TASKS = {
    r["题号"]: r
    for r in csv.DictReader(INPUT.read_text(encoding="utf-8-sig").splitlines())
}
assert len(TASKS) == 19
sys.path.insert(0, str(DB / "tools"))
_cwd = Path.cwd()
os.chdir(DB)
from v20 import source, panel
from external_run import workspace
from external_run.collect import BY_ID

os.chdir(_cwd)
SIL = {k for k in TASKS if k.startswith("case_")}
QA = {k for k in TASKS if k.endswith(("fd_0017", "fd_0021"))}
RTL = "cvdp_copilot_sdram_controller_0001"


def sha(data):
    return hashlib.sha256(
        data if isinstance(data, bytes) else data.encode()
    ).hexdigest()


def card(k):
    if k not in TASKS:
        raise KeyError(k)
    if k in SIL:
        p = source.SI / "tasks" / k
        return (
            "silicon",
            tomllib.loads((p / "task.toml").read_text())["metadata"]["eda_stage"],
            p,
        )
    file = TASKS[k]["原题位置"].split("/")[-1]
    f = source.cv.NV / file
    _, _, size, h = next(r for r in source.cv.assets() if r[0] == f)
    if not source.cv.valid(f, size, h):
        raise RuntimeError("dataset hash mismatch")
    s = file.removeprefix("cvdp_v1.1.0_").removesuffix(".jsonl")
    return (
        "qa" if k in QA else "code" if k == RTL else "commercial",
        s,
        source.cv.read_split(f, source.cv.SPLITS[s])[k],
    )


def ic_inputs(k):
    p = IC / "tasks/freepdk45/OpenRAM/cases" / k.split(".")[-1]
    lock = source.load(DB / "data/v3/lock.json")["groups"]["icdata"]
    paths = [p / "problem.md", p / "case.toml", *sorted((p / "materials").iterdir())]
    hashes = {str(x.relative_to(p)): sha(x.read_bytes()) for x in paths}
    for x in paths:
        if [x.stat().st_size, hashes[str(x.relative_to(p))]] != lock["files"][
            str(x.relative_to(IC))
        ]:
            raise RuntimeError("layout input drift")
    return dict(
        prompt=(p / "problem.md").read_text(),
        context={str(x.relative_to(p)): x.read_text() for x in paths[2:]},
        submission="Submit the nonempty GDSII layout file as specified. Do not substitute a written explanation.",
    ), hashes


def make(k):
    row = TASKS[k]
    obj = dict(
        id=k,
        suite=row["原基准"],
        device=row["对象"],
        url=row["原题位置"],
        label=row["任务"],
    )
    if k.startswith("freepdk45."):
        q, hashes = ic_inputs(k)
        obj.update(
            input_files=hashes,
            grader="ICLayout-Bench GDSII",
            blocked=(
                "Official interactive workspace was not run. Local JSON-to-GDSII replay "
                "passed DRC, LVS, parasitic extraction and post-layout simulation. "
                "Original score_layout result stored separately in ../layout/post/"
                + k.rsplit(".", 1)[-1] + "/summary.json"
            ),
        )
    else:
        c = card(k)
        group = (
            "silicon" if k in SIL else "extension" if c[0] == "commercial" else "cvdp"
        )
        rec = BY_ID[group + "/" + k]
        if source.seal(source.public(c)) != rec["input_hash"]:
            raise RuntimeError("source input drift")
        if k in SIL:
            if sha((c[2] / "tests/test.sh").read_bytes()) != rec["harness"]:
                raise RuntimeError("SiliconBench grader drift")
        elif (
            source.seal(c[2]) != rec["record"]
            or source.seal(c[2]["harness"]) != rec["harness"]
        ):
            raise RuntimeError("CVDP record drift")
        obj.update(
            record_sha256=rec.get("record", source.seal(source.public(c))),
            harness=rec["harness"],
            kind=c[0],
        )
        if k in SIL:
            p = c[2]
            m = source.public(c)
            del m["public_tree"]
            q = json.loads(
                workspace.select(m, workspace.tree(p / "environment/public"))
            )
            obj.update(
                grader="SiliconBench tests/test.sh",
                seeds=rec["seeds"],
                blocked="Pending fresh oracle and starter controls on isolated local toolchain.",
            )
        elif c[0] == "commercial":
            q = source.public(c)
            q["submission"] = (
                "Return only a JSON object keyed by relative paths of changed files. Each value must be the complete new file contents. No fences."
                if "input" not in c[2]
                else "Return only the complete new file for "
                + q["paths"][0]
                + ", without fences, explanations or comments outside the file."
            )
            obj.update(
                grader="NVIDIA CVDP commercial",
                blocked="Xcelium xrun and licensed commercial simulation environment unavailable.",
            )
        else:
            q = json.loads(panel.question(c))
            obj.update(
                grader=(
                    "NVIDIA CVDP BLEU-2 and ROUGE-2 both >0.40"
                    if k in QA
                    else "NVIDIA CVDP Harbor verifier"
                ),
                blocked="" if k in QA else "Pending isolated starter control.",
            )
    prompt = json.dumps(q, ensure_ascii=False, sort_keys=True)
    obj.update(
        prompt=prompt,
        prompt_sha256=sha(prompt),
        format=q["submission"],
        ready=not obj["blocked"],
    )
    return obj


def export():
    rows = [make(k) for k in TASKS]
    for r in rows:
        ctrl = BASE / "controls" / (r["id"] + ".json")
        if ctrl.exists():
            v = source.load(ctrl)
            if v["prompt_sha256"] != r["prompt_sha256"]:
                raise ValueError("prompt changed")
            r["ready"] = v["ok"]
            r["blocked"] = v["blocker"]
    path = BASE / "dispatch.jsonl"
    tmp = path.with_suffix(".new")
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    tmp.replace(path)
    print([(r["id"], len(r["prompt"]), r["ready"]) for r in rows])


if __name__ == "__main__":
    export()
