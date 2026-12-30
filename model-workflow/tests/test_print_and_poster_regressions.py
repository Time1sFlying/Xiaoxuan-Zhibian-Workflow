"""Read back local prints and editable poster text using only invented activities."""
import hashlib
import json
import re
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

from PIL import Image

from model import center, club_prints, editorial, layout, poster, scene_art, visual


def event(**changes):
    return dict(dict(event_id="test-print", mode="预告", name="无线电测向体验", account="校园科技社",
                     date="2032年4月6日14:00-17:00", place="北馆", deadline="2032年4月2日23:00",
                     detail="大家跟着电波找台。", signup="填写报名表", confirmed=True), **changes)


def draft(f, tagline="听一听电波"):
    action = f["signup"] if f["mode"] == "预告" else "现场记录"
    text = "\n".join([f["name"], tagline, f["date"], f["place"], action])
    return dict(title=f["name"], summary=f["detail"], body=text, poster=text)


def rows(root, field):
    return [node.text for node in root.findall(".//{*}text")
            if re.fullmatch(field + r"(?:-\d+)?", node.get("id", ""))]


class ClubPrints(TestCase):
    def test_whole_catalog_has_original_sources_and_public_examples(self):
        examples = {
            "paperdoor": ("立体书工坊", "为窗户安上拉条做成机关卡。"),
            "foley": ("雨落窗前", "把手指敲击伞布的声音录下来。"),
            "dialect": ("乡音进菜场", "试试用方言问价。"),
            "busgame": ("周日桌游", "拿到目的地卡后，分配车票。"),
            "shadow": ("光影漫步", "拍下晚风里的树影。"),
            "steambun": ("面点社开放日", "蒸出第一笼花卷。"),
            "radio": ("无线电测向体验", "大家跟着电波找台。"),
            "circuit": ("半导体开放日", "演示晶圆光刻。"),
            "basket": ("篮球体验日", "练习三分球。"),
            "badminton": ("羽毛球赛", "本届增设混双。"),
            "library": ("图书馆开放日", "学习检索馆藏。"),
            "paper": ("纸艺体验", "把剪好的团花带回家。"),
            "joinery": ("鲁班锁挑战", "拆解木件后再拼装。"),
            "course": ("校园定向赛", "各组在地图上标出检查点。"),
            "river": ("龙舟赛", "队员沿着水道竞速。"),
            "crew": ("志愿者招募", "班次和时段可以自选。"),
            "wheel": ("便民服务日", "现场检修自行车。"),
            "fair": ("手作集市", "各个摊位从西门依次排开。"),
            "vinyl": ("校园音乐会", "大家聆听乐团合奏。"),
            "talk": ("校园讲座", "观众可以向嘉宾提问。"),
            "draft": ("校园征文", "每份来稿都需要标题。"),
            "quiz": ("科学知识竞赛", "分组抢答题目。"),
            "calendar": ("活动安排", "活动时间由上午改为下午。"),
            "binding": ("古籍保护体验", "从装帧开始。"),
            "rubbing": ("版画小组", "用滚筒上墨。"),
            "dyebath": ("非遗体验", "在棉布上尝试扎染。"),
            "seeds": ("阳台种植", "每个小组一起分苗。"),
            "seal": ("篆刻交流", "同学们带上自己的印谱。"),
            "classical": ("弦乐夜", "同台演奏古典音乐。"),
            "board": ("棋艺体验", "国际象棋从王车易位讲起。"),
            "go": ("棋类比赛", "围棋先开赛。"),
            "taichi": ("太极扇展演", "还会展示八法五步。"),
            "charity": ("旧书义卖", "清点善款后当场捐赠。"),
            "choir": ("校歌合唱赛", "由女高音声部领唱。"),
            "immersive": ("VR体验", "戴上头显看展。"),
            "broadcast": ("校园广播", "每天中午播出。"),
            "bookshow": ("主题书展", "本次书展展出学生自制的书。"),
            "fieldrec": ("声音地图", "戴起耳机，采集流水声。"),
            "starchart": ("室内识星", "在教室里转动星盘。"),
            "noodles": ("家乡面食分享", "师傅带着同学们擀面。"),
            "volley": ("排球联赛", "明天开始小组赛。"),
            "stamps": ("春日游园会", "凭打卡券到各摊位盖章。"),
            "singer": ("校园歌手大赛", "选手们将分组登台。"),
        }
        root = club_prints.ROOT
        source = (root.parent / "training/graphics/club_prints.cjs").read_text(encoding="utf-8")
        keys = {"print_" + k for k in re.findall(r"""\bart\(\s*["'](\w+)["']""", source)}
        self.assertEqual({"print_" + k for k in examples}, keys)
        self.assertEqual(keys, {p.stem for p in root.glob("print_*.png")})
        self.assertEqual(keys, set(club_prints.PRINTS))
        self.assertEqual(keys, set(json.loads((root / "社团版画.json").read_text(encoding="utf-8"))))
        for key in sorted(keys):
            with self.subTest(key=key):
                path = root / (key + ".png")
                with Image.open(path) as image:
                    self.assertEqual((image.format, image.size), ("PNG", (1500, 1000)))
                    image.verify()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(club_prints.BY_HASH[digest], key)
                self.assertNotIn(digest, scene_art.BY_HASH)
                self.assertEqual(visual.THEMES[key], tuple(club_prints.PRINTS[key]["colors"]))
                self.assertEqual(visual.STOCK[key], club_prints.PRINTS[key]["label"])
        for kind, (name, detail) in examples.items():
            with self.subTest(kind=kind):
                f = event(name=name, detail=detail, mode="通知" if kind == "calendar" else "预告")
                self.assertEqual(club_prints.match(f), "print_" + kind)

    def test_similar_words_do_not_override_other_subjects_or_cancellations(self):
        for name,detail in (("雨夜散步","一起听雨。"),("取景练习","在广场拍照。"),
                            ("学生公交调研","问卷提交后可领取车票。"),("乡音收集","用方言读一段童谣。"),
                            ("家常面点","小组练习包饺子。"),("猫咪摄影","给校园小猫拍照。")):
            self.assertNotIn(club_prints.match(event(name=name,detail=detail)),
                             {"print_foley","print_shadow","print_busgame","print_dialect","print_steambun","print_paperdoor"})
        for note in ("市集取消。","活动待定。","时间另行通知。","整个市集改为线上。"):
            self.assertFalse(club_prints.match(event(name="校园集市",detail="逛摊集章。\n"+note)))
        intro="欢迎来逛摊。\n竞标答辩暂定3月24日15:00，具体安排另行通知。"
        self.assertEqual(club_prints.match(event(name="爱心市集",detail=intro)),"print_fair")
        self.assertFalse(club_prints.match(event(name="爱心市集",detail=intro+"\n市集另行通知。")))

    def test_replaced_art_disables_only_the_affected_design(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = {k: club_prints.PRINTS[k] for k in ("print_radio", "print_crew")}
            (root / "社团版画.json").write_text(json.dumps(catalog), encoding="utf-8")
            for key in catalog:
                name = key + ".png"
                (root / name).write_bytes((club_prints.ROOT / name).read_bytes())
            self.assertEqual(club_prints.catalog(root), catalog)
            (root / "print_radio.png").write_bytes((root / "print_crew.png").read_bytes())
            self.assertEqual(set(club_prints.catalog(root)), {"print_crew"})
            with patch.object(visual, "LIBRARY", root), self.assertRaises(ValueError):
                visual.make(root / "hero.png", "print_radio")

    def test_public_evidence_is_required_even_for_an_exact_title(self):
        for detail in ("", "欢迎参加。", "学号和电台呼号须登记。", "发射机采购预算另计。",
                       "内部安排：调试发射机。", "工作人员调试发射机。",
                       "写作风格：开头写发射机，语气活泼。", "写作风格\n开头写发射机，语气活泼。",
                       "上学期曾经演示过发射机。", "活动不使用发射机。", "大家跟着电波找台。活动已取消。",
                       "1. 介绍：大家围坐一圈。\n2. 交流：聊聊感想。\n筹备分工\n组员调试发射机。"):
            with self.subTest(detail=detail):
                self.assertFalse(center.illustration(event(detail=detail))["key"])
        for detail in ("地点：篮球场。", "主办单位：篮球协会。"):
            with self.subTest(detail=detail):
                self.assertFalse(center.illustration(event(name="篮球联赛", detail=detail))["key"])
        f = event(name="开放日", account="无线电测向协会", place="业余无线电教室")
        self.assertFalse(center.illustration(f)["key"])
        public = event(detail="筹备分工\n组员摆放桌椅。\n活动内容\n大家跟着电波找台。")
        self.assertEqual(center.illustration(public)["key"], "print_radio")

    def test_visual_directions_cannot_override_a_public_activity(self):
        for account, note in (("摄影社", "写作风格：像在暗房冲洗胶卷一样描述。"),
                              ("话剧社", "配图建议：舞台上有两只话筒。"),
                              ("校园摄影社", "配图建议：翻开老照片，重返取景地。"),
                              ("活动社", "写作风格：大家交换手写的纸片，翻到背面留言，回应烦恼。")):
            with self.subTest(account=account):
                f = event(account=account, detail="大家跟着电波找台。\n" + note)
                self.assertEqual(center.illustration(f)["key"], "print_radio")

    def test_calendar_requires_a_real_change_in_a_notice(self):
        for detail in ("活动时间未调整。", "活动时间不作调整。", "活动时间拟调整。",
                       "活动时间调整方案已撤回。", "往年活动时间调整至上午。", "内部安排：活动时间调整为周三。"):
            with self.subTest(detail=detail):
                self.assertFalse(center.illustration(event(mode="通知", name="活动安排", detail=detail))["key"])
        self.assertEqual(center.illustration(event(mode="通知", detail="活动地点移至北馆。"))["key"],
                         "print_calendar")

    def test_specific_scene_and_explicit_choices_take_priority(self):
        music = event(name="校园音乐会", detail="台上是吉他弹唱。")
        self.assertEqual(club_prints.match(music), "print_vinyl")
        self.assertEqual(center.illustration(music)["key"], "acoustic")
        for prefix in ("写作风格：", "配图建议：", "筹备分工\n"):
            with self.subTest(prefix=prefix):
                self.assertFalse(center.illustration(dict(music, detail=prefix + music["detail"]))["key"])
        preview = center.illustration(event(artStyle="photo"))
        self.assertEqual((preview["key"], preview["matchedStyle"]), ("print_radio", "graphic"))
        self.assertEqual(preview["alt"], club_prints.PRINTS["print_radio"]["alt"])
        with TemporaryDirectory() as folder:
            for theme, expected in (("auto", "print_radio"), ("lake", "lake"), ("print_quiz", "print_quiz")):
                with self.subTest(theme=theme):
                    request = dict(facts=event(), theme=theme, guided=True, localWriter=False,
                                   style="像篮球联赛回顾那样写，开头写投篮。")
                    result = center.create(request, store=Path(folder), text_only=True)
                    self.assertFalse(result["errors"])
                    self.assertEqual(result["theme"], expected)

    def test_alt_text_follows_actual_pixels_even_after_upload(self):
        f = event()
        copy = draft(f)
        md = "# " + copy["title"] + "\n\n" + copy["body"] + "\n\n---\n\n文案丨校园科技社"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "hero.png"
            photo = BytesIO()
            Image.new("RGB", (90, 60), "#134159").save(photo, format="PNG")
            for upload in (None, photo):
                with self.subTest(upload=bool(upload)):
                    visual.make(path, "print_radio", photo=upload)
                    plan = layout.build(f, copy, md, art=poster.load_art(path))
                    alt = [b["alt"] for b in plan["blocks"] if b.get("asset") == "hero"]
                    self.assertEqual(len(alt), 1)
                    if upload:
                        with Image.open(path) as image:
                            self.assertEqual(image.size, (90, 60))
                        self.assertNotIn(club_prints.PRINTS["print_radio"]["alt"], alt)
                    else:
                        self.assertEqual(alt, [club_prints.PRINTS["print_radio"]["alt"]])


class PosterFacts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.art = poster.load_art(club_prints.ROOT / "print_radio.png")

    def render(self, f, *, copy=None, warnings=None, **options):
        theme = dict(paper="#ffffff", ink="#173036", accent="#981717", **options)
        drawings = poster.design(f, copy or draft(f), self.art, theme, warnings)
        return {k: ET.fromstring(svg) for k, svg in drawings.items()}

    def assert_sessions(self, root, f):
        lines = rows(root, "date")
        self.assertEqual("".join(lines), f["date"])
        for interval in ("09:00-11:30", "14:00-17:00"):
            self.assertTrue(any(interval in line for line in lines), lines)
        self.assertEqual("".join(rows(root, "deadline")), f["deadline"])

    def test_only_system_placeholders_are_omitted_from_a_proof(self):
        f=event(past_event=True,review_mode="draft",account="主办单位待确认",date="时间待确认",
                place="地点待确认",relatedClub="风铃社",emptyAccount=True,emptyDate=True,emptyPlace=True)
        for options in ({},{"layout":"story"},{"poster_layout":"spread"}):
            for name,root in self.render(f,**options).items():
                text="".join(n.text or "" for n in root.findall(".//{*}text"))
                self.assertNotIn("待确认",text)
                self.assertIn("活动社团 · 风铃社",text)
                self.assertNotIn("主办",text)
                self.assertIn("往期",text)
        for item in (dict(f,review_mode="release"),dict(f,emptyAccount=False,emptyPlace=False,emptyDate=False)):
            self.assertEqual(poster.print_fields(item),item)
        explicit=dict(f,date="6月6日，13:30-16:00",place="广场",account="手作协会")
        page=self.render(explicit,poster_layout="spread")["海报"]
        self.assertEqual("".join(rows(page,"date")),explicit["date"])
        self.assertFalse(any(t.startswith("，") for t in rows(page,"date")))
        for field,key in (("location","place"),("organization","account")):
            self.assertEqual("".join(rows(page,field)),explicit[key])

    def test_two_sessions_never_break_inside_a_time_range(self):
        for separator in ("，", "及下午", " / "):
            with self.subTest(separator=separator):
                f = event(date="2032年4月6日上午09:00-11:30" + separator + "14:00-17:00")
                root = self.render(f, poster_layout="spread")["海报"]
                self.assert_sessions(root, f)

    def test_guided_and_long_fallback_keep_the_full_registration_route(self):
        instructions = ("请在社团服务主页选好场次并填写报名表，每人只能提交一次。收到确认邮件后，"
                        "请在规定时间内到场，凭邮件和本人有效证件在北馆门口核验。")
        for signup in ("填写报名表", instructions):
            with self.subTest(signup=signup):
                f = event(name="无线电测向志愿者招募", signup=signup)
                root = self.render(f, poster_layout="spread")["海报"]
                if signup == instructions:
                    self.assertGreater(len(rows(root, "access")), 1)
                else:
                    self.assertIsNotNone(root.find(".//{*}g[@id='composition-spread']"))
                for key, source in (("event", "name"), ("date", "date"), ("location", "place"),
                                    ("access", "signup"), ("deadline", "deadline")):
                    self.assertEqual("".join(rows(root, key)), f[source])

    def test_oversized_draft_route_does_not_damage_other_fields(self):
        # Force the compact information panel with an intentionally overlong route.
        f = event(date="2032年4月6日09:00-11:30，14:00-17:00", review_mode="draft",
                  signup="填写报名表并提交确认资料，再联系签到台。" * 25)
        warnings = []
        root = self.render(f, warnings=warnings)["海报"]
        self.assertTrue(any("参与" in warning for warning in warnings))
        self.assert_sessions(root, f)

    def test_no_duplicate_or_unconfirmed_cutoff(self):
        f = event(signup="请于2032年4月2日23:00前填写报名表")
        for layout_name in ("spread", ""):
            with self.subTest(layout=layout_name):
                root = self.render(f, poster_layout=layout_name)["海报"]
                self.assertEqual("".join(rows(root, "access")), f["signup"])
                self.assertFalse(rows(root, "deadline"))
        for value in ("", "待核实", "待确认", "4月2日\n另行说明"):
            self.assertFalse(poster.cutoff(event(deadline=value), "填写报名表"))

    def test_same_day_sessions_expire_together_only_after_the_last_day(self):
        f = event(date="2032年4月6日09:00-11:30，14:00-17:00")
        self.assertTrue(editorial.is_past(f, today=date(2032, 4, 7)))
        self.assertFalse(editorial.is_past(f, today=date(2032, 4, 6)))
        self.assertFalse(editorial.is_past(dict(f, date="2032年4月6日09:00-11:30，4月9日14:00-17:00"),
                                           today=date(2032, 4, 7)))

    def test_past_and_recap_posters_do_not_reopen_registration(self):
        for options in ({}, {"layout": "story"}, {"poster_layout": "spread"},
                        {"poster_layout": "spread", "generatedPhoto": True}):
            with self.subTest(options=options):
                f = event(past_event=True, signup="请扫码报名志愿服务")
                for name, root in self.render(f, copy=draft(f, "欢迎报名"), **options).items():
                    text = "".join(node.text or "" for node in root.findall(".//{*}text"))
                    self.assertNotIn(f["signup"], text, name)
                    self.assertNotIn(f["deadline"], text, name)
                    self.assertIn("请勿报名", "".join(rows(root, "mark")), name)
                    if options.get("generatedPhoto"):
                        self.assertIn("AI生成", "".join(rows(root, "mark")), name)
                    self.assertNotIn("欢迎报名", text, name)
        f = event(mode="回顾", detail="同学们跟着电波找到了电台。", signup="请扫码报名志愿服务")
        self.assertEqual(center.illustration(f)["key"], "print_radio")
        for variant in ("", "gallery"):
            with self.subTest(variant=variant):
                root = self.render(f, poster_layout=variant)["海报"]
                self.assertIn("回顾", "".join(rows(root, "type")))
                self.assertNotIn(f["signup"], "".join(rows(root, "access")))
                self.assertFalse(rows(root, "deadline"))
