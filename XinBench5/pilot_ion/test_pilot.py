"""Offline synthetic checks only. No provider calls or official files needed."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pilot as p


def fixture():
    data = {}
    for split, n, offset, month in [("train", 4, 0, 1), ("valid", 10, 4, 2)]:
        x = ["uid,e,current,next,measurement,observation,duration"]
        y = ["key,duration_interval,setup_result,duration"]
        for i in range(n):
            equip = "A" if i < 2 else ("B" if split == "train" else "C")
            num = offset + i
            seconds = [120, 360, 480, 380][i] if split == "train" else 360 + int(i == 7)
            x.append(f"e{num},{equip},A,B,{num},2000-{month:02d}-{i + 1:02d},0")
            y.append(f"e{num},{int(seconds > 360)},{int(i == 1)},{seconds}")
        data[f"x_{split}.csv"] = ("\n".join(x) + "\n").encode()
        data[f"y_{split}.csv"] = ("\n".join(y) + "\n").encode()
    tables, overview = p.decode(data, ",")
    s = p.schema_stub(overview, ",")
    s.update(
        key_x=[0],
        key_y=[0],
        equipment_x=[1],
        recipe_current_x=[2],
        recipe_next_x=[3],
        extra_x=[4],
        time_x=5,
        availability_review="synthetic fixture",
    )
    return tables, overview, s


class PilotChecks(unittest.TestCase):
    def test_reject_substitute_source(self):
        with TemporaryDirectory() as td:
            path = Path(td)
            with self.assertRaisesRegex(ValueError, "missing official"):
                p.catalog(path)
            (path / "x_train.csv").write_text("Not the official file")
            with self.assertRaisesRegex(ValueError, "checksum"):
                p.catalog(path)

    def test_labels_and_metrics(self):
        m, _g, y, _x = p.projection(*fixture())
        self.assertIs(m["official_score"], None)
        self.assertFalse(m["admitted"])
        self.assertEqual(m["unresolved"], [])
        self.assertEqual(y["valid"][0], (0, 0, 360.0))
        self.assertEqual(y["valid"][7], (0, 1, 361.0))
        perfect = p.score(y["valid"], y["valid"])
        self.assertEqual(perfect["failure_recall"], 1)
        self.assertEqual(perfect["duration_mae_seconds"], 0)
        self.assertEqual(perfect["prolonged_ece10"], 0)
        tied = p.score([(0.1, 0.5, 360)] * 10, y["valid"])
        self.assertEqual(tied["hits"], 0)
        self.assertEqual(tied["misses"], 1)
        self.assertEqual(tied["false_alarms"], 1)
        self.assertEqual(tied["failure_recall"], 0)
        self.assertAlmostEqual(tied["failure_brier"], 0.09)
        self.assertAlmostEqual(tied["failure_ece10"], 0)
        self.assertAlmostEqual(tied["prolonged_brier"], 0.25)
        self.assertAlmostEqual(tied["prolonged_ece10"], 0.4)
        self.assertAlmostEqual(tied["duration_mae_seconds"], 0.1)
        self.assertIsNone(p.score([(0, 0, 1)] * 10, [(0, 0, 1)] * 10)["failure_recall"])

    def test_train_only_baseline(self):
        _, g, y, _ = p.projection(*fixture())
        pooled, grouped, unseen = p.baselines(g, y["train"])
        self.assertEqual(pooled, [(0.25, 0.5, 370)] * 10)
        self.assertEqual(grouped[:2], [(0.5, 0, 240)] * 2)
        self.assertEqual(grouped[2:], pooled[2:])
        self.assertEqual(unseen, 8)

    def test_projection_has_no_label_or_key(self):
        m, _g, y, x = p.projection(*fixture())
        with TemporaryDirectory() as d:
            dst = Path(d) / "clean"
            p.export(dst, m, x, y["train"])
            with (dst / "valid.csv").open() as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["i", "x1", "x2", "x3", "x4"])
            self.assertEqual(rows[1], ["0", "A", "A", "B", "4"])
            self.assertEqual(len(rows), 11)
            with self.assertRaises(FileExistsError):
                p.export(dst, m, x, y["train"])

    def test_contract_binds_source_and_schema(self):
        t, o, s = fixture()
        m, *_ = p.projection(t, o, s)
        m2, *_ = p.projection(t, o, s | {"extra_x": []})
        self.assertNotEqual(m["contract_sha256"], m2["contract_sha256"])
        o["x_train.csv"]["sha256"] = "0" * 64
        m3, *_ = p.projection(t, o, s)
        self.assertNotEqual(m["contract_sha256"], m3["contract_sha256"])

    def test_array_defects(self):
        raw = {f: b"x,y\n1,2\n" for f in p.MD5}
        for bad in [b"", b"a,b\n1,2\n", b"x,y\n1\n", b"x,y\n1,2\n2,3\n"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                p.decode(raw | {"x_train.csv": bad}, ",")

    def test_bad_schema(self):
        t, o, s = fixture()
        for patch in (
            {"extra_x": [6]},
            {"extra_x": [5]},
            {"extra_x": [0]},
            {"extra_x": [1]},
            {"extra_x": [True]},
            {"key_y": [1]},
            {"x_header": []},
            {"availability_review": ""},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                p.projection(t, o, s | patch)

    def test_bad_rows(self):
        for col, v in [
            (0, "badkey"),
            (1, "1"),
            (2, "2"),
            (3, "361"),
            (3, "nan"),
            (3, "-1"),
        ]:
            t, o, s = fixture()
            t["y_valid.csv"][0][col] = v
            with self.subTest(col=col, v=v), self.assertRaises(ValueError):
                p.projection(t, o, s)
        t, o, s = fixture()
        t["y_valid.csv"][0][0] = t["x_valid.csv"][0][0] = "e0"
        with self.assertRaisesRegex(ValueError, "repeated event"):
            p.projection(t, o, s)

    def test_diagnostics(self):
        t, o, s = fixture()
        t["x_valid.csv"][0][5] = "2000-01-03"
        t["x_valid.csv"][0][4] = "0"
        m, *_ = p.projection(t, o, s)
        self.assertEqual(
            m["unresolved"], ["no_strict_time_split", "identical_X_profiles_to_review"]
        )
        m, *_ = p.projection(
            t,
            o,
            s
            | {
                "key_x": [],
                "key_y": [],
                "time_x": None,
                "equipment_x": [],
                "recipe_next_x": [],
            },
        )
        self.assertTrue(
            set(m["unresolved"])
            >= {
                "row_alignment_unproven",
                "no_observation_time",
                "equipment_missing",
                "recipe_transition_missing",
            }
        )

    def test_submission(self):
        m, _g, y, _x = p.projection(*fixture())
        obj = {
            "contract_sha256": m["contract_sha256"],
            "predictions": [[i, *row] for i, row in enumerate(y["valid"])],
        }
        self.assertEqual(p.parse_submission(obj, m), y["valid"])
        with self.assertRaises(ValueError):
            p.parse_submission(obj | {"contract_sha256": "bad"}, m)
        with self.assertRaises(ValueError):
            p.parse_submission(obj | {"predictions": []}, m)
        for row in (
            [True, 0, 1, 0],
            [2, 0, 1, 0],
            [0, True, 1, 0],
            [0, 1, 2, 0],
            [0, 1, 1, -1],
            [0, 1, 1, float("inf")],
            [0, None, 0, 1],
            [0, 1, 1, 0, 3],
        ):
            obj["predictions"][0] = row
            with self.subTest(row=row), self.assertRaises(ValueError):
                p.parse_submission(obj, m)

    def test_strict_json(self):
        with TemporaryDirectory() as td:
            f = Path(td) / "x.json"
            for text in ('{"p":0,"p":1}', '{"x":NaN}', '{"s":Infinity}'):
                f.write_text(text)
                with self.assertRaises(ValueError):
                    p.read_json(f)


if __name__ == "__main__":
    unittest.main()
