import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from model import copy_compare, studio


class ReadingComparison(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.items = []
        for who, line in [("原始稿", "换个角度看月亮。"), ("人工改稿", "今晚去桥边？")]:
            folder = self.root / (who + " 100%#")
            folder.mkdir()
            draft = dict(title="演示", body=line+"\n\n</script><img src=x>", summary="非公开摘要")
            (folder/"稿件.json").write_text(json.dumps(draft))
            (folder/"审核.json").write_text(json.dumps(dict(response_hash=studio.checksum(draft))))
            (folder/"project.json").write_text("内部排班")
            (folder/"手机试读.html").write_text("演示")
            self.items.append((who, folder))

    def test_portable_output_omits_metadata_and_handles_html(self):
        out, hidden = self.root/"对照.html", self.root/"盲读.html"
        copy_compare.create(self.items, "题目", out, hidden)
        local = out.read_text(encoding="utf8")
        blind = hidden.read_text(encoding="utf8")
        self.assertIn("人工改稿", local)
        self.assertIn("%20", local)
        self.assertIn("%25%23", local)
        for token in ("原始稿", "人工改稿", str(self.root), "手机试读.html"):
            self.assertNotIn(token, blind)
        for page in (local, blind):
            self.assertNotIn("非公开摘要", page)
            self.assertNotIn("内部排班", page)
            self.assertNotIn("</script><img", page)
            self.assertIn("今晚去桥边", page)
        self.assertRaises(ValueError, copy_compare.create, self.items, "题目", out)
        self.assertRaises(ValueError, copy_compare.create, self.items, "题目", hidden, hidden)

    def test_wrong_version_or_duplicate_copy(self):
        out = self.root/"out.html"
        entries = [self.items[0], ("另一版", self.items[0][1])]
        self.assertRaises(ValueError, copy_compare.pack, entries, "题目", out)
        (self.items[0][1]/"审核.json").write_text('{"response_hash":"bad"}')
        self.assertRaises(ValueError, copy_compare.create, self.items, "题目", out)
        self.assertFalse(out.exists())

    def test_tally_by_hash_not_position(self):
        manifest = copy_compare.pack(self.items, "稿件", self.root/"盲读.html", blind=True)
        vote = dict(ballot="unit", schema=manifest["schema"], group=manifest["group"], note="不会被计票程序输出",
                    picks={"正文": "none", "开场": manifest["rows"][0]["id"]})
        f = self.root/"one.json"
        f.write_text(json.dumps(vote))
        tally = copy_compare.summarize(self.items, [f])
        self.assertEqual(tally, copy_compare.summarize(self.items[::-1], [f]))
        self.assertNotIn("不会被计票程序输出", str(tally))
        self.assertEqual(tally["有效表单数"], 1)
        self.assertEqual(tally["按项计票"]["正文"]["都想改"], 1)
        self.assertEqual(sum(tally["按项计票"]["信息"].values()), 0)
        self.assertEqual(sum(tally["按项计票"]["开场"].values()), 1)
        self.assertRaises(ValueError, copy_compare.summarize, self.items, [f, f])
        for edits in [dict(group="unrelated"), dict(picks={}), dict(picks={"正文": "B"}), dict(picks={"x": "none"})]:
            f.write_text(json.dumps({**vote, **edits}))
            self.assertRaises(ValueError, copy_compare.summarize, self.items, [f])
class StudioReading(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ids=["a"*32,"b"*32,"c"*32]
        for index,uid in enumerate(self.ids):
            folder=self.root/uid
            folder.mkdir()
            f=dict(name="观星夜",account="示例",date="2031 年 4 月",mode="预告",detail="内部预算不拷走")
            copy=dict(title="看月亮",body="一起看月亮。"+str(index),summary="未使用的摘要")
            self.write(folder/"project.json",dict(id=uid,facts=f,copy=copy,provider="写作来源",available=["word","phone"]))
            self.write(folder/"审核.json",dict(errors=[],response_hash=studio.checksum(copy)))
            self.write(folder/"稿件.json",copy)

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data),encoding="utf8")

    def test_blind_output_has_no_provider_project_or_links(self):
        page=copy_compare.served(self.root,self.ids)
        blind=copy_compare.served(self.root,self.ids,blind=True)
        self.assertIn("/reading/blind/"+",".join(self.ids),page)
        self.assertIn("/out/"+self.ids[2]+"/phone",page)
        self.assertIn("写作来源",page)
        for value in ("内部预算不拷走","未使用的摘要",str(self.root)):
            self.assertNotIn(value,blind)
            self.assertNotIn(value,page)
        for value in (*self.ids, "写作来源", "/out/", "/reading/"):
            self.assertNotIn(value,blind)
        self.assertIn("一起看月亮。",blind)

    def test_explicit_selection_for_one_event_only(self):
        x,y,z=self.ids
        for ids in ((x,),(x,x),(x,".."),(x,"/tmp"), (x,"a"*32+"/..")):
            self.assertRaises(ValueError,copy_compare.served,self.root,ids)
        project=self.root/z/"project.json"
        record=studio.read(project)
        record["facts"]["date"]="2032 年 4 月"
        self.write(project,record)
        self.assertRaises(ValueError,copy_compare.served,self.root,self.ids)
        self.write(self.root/y/"稿件.json",dict(title="未审核",body="另一版"))
        self.assertRaises(ValueError,copy_compare.served,self.root,[x,y])

    def test_no_unchecked_export_through_links(self):
        uid=self.ids[1];folder=self.root/uid
        report=folder/"审核.json"
        report.rename(self.root/"old.json")
        self.assertRaises(ValueError,copy_compare.served,self.root,self.ids)
        try:
            report.symlink_to(self.root/"old.json")
        except OSError:
            self.skipTest("当前平台不能建立测试用符号链接")
        self.assertRaises(ValueError,copy_compare.served,self.root,self.ids)
