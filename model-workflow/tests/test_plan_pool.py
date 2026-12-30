"""Public plan rotation and intake. No downloaded text is needed to run this test."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from model import center
from training.writing import plan_pool as pool


def record(index, school="甲大学", split="轮换", kind="策划书"):
    return dict(id=f"P{index}", school=school, split=split, kind=kind, title="假想活动",
                path=f"{index}.txt", sha256="")


class RotationTests(TestCase):
    def test_distinct_rounds_and_holdout(self):
        records = [record(n, "甲大学" if n < 4 else "乙大学") for n in range(1, 7)]
        records.extend([record(7, split="开发"), record(8, split="留出"),
                        record(9, kind="活动通知")])
        batches = pool.schedule(records, count=2)
        self.assertEqual(len(batches), 3)
        self.assertTrue(all(len({r["school"] for r in b}) == 2 for b in batches))
        self.assertEqual({r["id"] for b in batches for r in b}, {f"P{i}" for i in range(1, 7)})
        self.assertEqual(batches, pool.schedule(records[::-1], count=2))
        self.assertEqual(pool.schedule(records, group="holdout"), [[records[7]]])
        self.assertEqual(pool.schedule(records, group="development"), [[records[6]]])
        self.assertEqual(sum(map(len, pool.schedule(records, group="review", notices=True))), 8)
        for bad in (True, 0, 50):
            with self.assertRaises(ValueError):
                pool.schedule(records, count=bad)

    def test_validate_and_recheck_before_reading(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            manifest = base / "sources.json"
            raw = "活动地点：小剧场\n活动时间：2031 年 3 月 30 日\n".encode()
            row = dict(record(1), sha256=sha256(raw).hexdigest())
            for n in (1, 2):
                (base / f"{n}.txt").write_bytes(raw)

            def load(rows):
                manifest.write_text(json.dumps(rows), encoding="utf-8")
                return pool.load(manifest)

            self.assertEqual(load([row]), [row])
            result = pool.measure(manifest, [row])
            self.assertEqual(result["present"]["place"], 1)
            self.assertNotIn("小剧场", str(result))
            for bad in ([row, row], [row, dict(row, id="P2", path="2.txt")],
                        [dict(row, path="../1.txt")], [dict(row, path=str(base / "1.txt"))],
                        [dict(row, sha256="0" * 64)], [dict(row, split="未知")]):
                with self.assertRaises(ValueError):
                    load(bad)
            (base / row["path"]).write_text("改变后的内容", encoding="utf-8")
            with self.assertRaises(ValueError):
                pool.measure(manifest, [row])


class PlanIntakeTests(TestCase):
    def test_nested_headings_and_staff_filtering(self):
        f = center.extract("""校园弦乐会活动策划书
1.活动时间：2031年3月21日 18:30
【活动地点】北楼101活动室
（1）活动对象：本校本科生
二、活动流程
（一）前期准备
负责同学负责联系场地
场务调试灯光
成员集合
（二）现场流程
观众入场，听一首吉他独奏。
学生乐队进行弹唱。""", ai=False, with_proof=True)
        self.assertEqual(f["name"], "校园弦乐会活动")
        self.assertTrue(any("首页标题" in s for s in f["checks"]))
        self.assertEqual(f["date"], "2031年3月21日 18:30")
        self.assertEqual(f["place"], "北楼101活动室")
        self.assertEqual(f["audience"], "本校本科生")
        self.assertEqual(f["detail"], "观众入场，听一首吉他独奏。\n学生乐队进行弹唱。")

    def test_conflicting_venue_in_narrative(self):
        f = center.extract("""校园接力活动策划书
活动时间：2031年3月21日 18:30
活动地点：北楼101活动室
本次活动场地选取在学校操场，活动需维持秩序。""", ai=False, with_proof=True)
        self.assertEqual(f["place"], "")
        self.assertTrue(any("地点" in s and "留空" in s for s in f["checks"]))
        self.assertTrue(any(a["field"] == "place" and a["conflict"] for a in f["proof"]["locations"]))

    def test_do_not_mix_multiple_dates_and_rooms(self):
        f = center.extract("""一、活动主题：校园拓印
二、活动时间：2031年3月21日 18:30
三、活动地点：北楼101活动室
活动时间：2031年3月22日 19:00
活动地点：南楼102活动室""", ai=False, with_proof=True)
        self.assertEqual((f["date"], f["place"]), ("", ""))
        self.assertTrue(f["checks"])
