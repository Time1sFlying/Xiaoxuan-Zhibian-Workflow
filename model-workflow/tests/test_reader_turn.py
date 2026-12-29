"""A question can move the subject, never the role, rights, or duty."""
from copy import deepcopy
from unittest import TestCase

from model import drafts, guided_draft, reader_turn


def preview(*rows):
    return dict(name="茶社开放日", mode="预告", account="南园茶社", confirmed=True,
                place="茶室", date="2031 年 4 月 5 日 12:30", signup="在活动页填表。",
                detail="\n".join(rows), credits={}, event_id="new-reader", demo=True)


def draft(f):
    return drafts.normalize(f, dict(body=drafts.local_body(f)), [])


def arrange(f, **kw):
    return guided_draft.arrange(f, draft(f), material_layout="letter", **kw)


class ReaderTurn(TestCase):
    tea = "茶社老师现场示范如何用竹筅打出茶沫。"
    next = "席间可以向老师提问。"

    def test_actor_survives_in_both_fields_and_the_story_stays_in_order(self):
        f = preview(self.tea, self.next)
        before = deepcopy(f)
        out, trace = arrange(f)
        self.assertEqual(f, before)
        self.assertEqual(trace["reader"]["pair"], "示范")
        self.assertEqual(trace["order"], ["正文1", "时地", "报名"])
        self.assertEqual(out["summary"], "如何用竹筅打出茶沫？茶社老师现场示范。")
        self.assertEqual(out["poster"].splitlines()[1], "茶社老师现场示范")
        self.assertEqual(out["body"].count("竹筅"), 1)
        offsets = [out["body"].index(s) for s in
                   ["请勿发布", "竹筅", "茶社老师", self.next, f["date"], f["signup"]]]
        self.assertEqual(offsets, sorted(offsets))
        self.assertNotIn("亲自",trace["reader"]["advice"])
        self.assertFalse(trace["added_lead"])

    def test_other_demonstrators_and_equipment(self):
        self.assertEqual(reader_turn.demonstration("修理社的学长现场示范如何把铃铛装回车把。"),
                         ("如何把铃铛装回车把？", "修理社的学长现场示范。"))
        self.assertEqual(reader_turn.demonstration("摄影师用投影演示相机怎样记录光线。"),
                         ("相机怎样记录光线？","摄影师用投影演示。"))
        for s in ("教练不会现场示范如何跳过横杆。", "拟邀老师现场示范怎样用墨拓印。",
                  "请老师演示怎样把绳子编成手环。", "老师示范如何让同学们报名参赛。"):
            self.assertIsNone(reader_turn.demonstration(s), s)

    def test_keep_the_group_and_the_two_different_actors(self):
        s = "每组从戏单里选一折，昆曲社的同学现场演唱。"
        f = dict(preview(s), name="昆曲午场")
        out, trace = arrange(f)
        self.assertEqual(trace["reader"]["pair"], "自选")
        self.assertEqual(out["summary"], "戏单里，你们组想选哪一折？每组一折，昆曲社的同学现场演唱。")
        self.assertNotIn("你来唱",out["body"])
        self.assertIn("每组一折",out["body"])
        self.assertEqual(reader_turn.select_one("每人挑一张社刊里的照片，给它写一段图说。"),
                         ("社刊里的照片，你想挑哪一张？","每人一张，给它写一段图说。"))
        self.assertEqual(reader_turn.select_one("每组从六张地图里挑一张，交给领队画路线。"),
                         ("六张地图里，你们组想挑哪一张？","每组一张，交给领队画路线。"))

    def test_do_not_invent_questions_or_remove_eligibility(self):
        for s in ("如果每组从戏单里选一折，昆曲社的同学现场演唱。", "每组挑一位同学，负责登记人员名单。",
                  "每人选一张海报并投票，获奖者可以领奖。", "每组从活动中选一段，按时交给负责同学。"):
            self.assertIsNone(reader_turn.select_one(s), s)
        f = preview(self.tea, self.next)
        for kw in [dict(mode="回顾"),dict(past_event=True),dict(required=[self.tea]),
                   dict(deadline="周四中午"),dict(name="茶社招新"),dict(credit_check=True)]:
            self.assertIsNone(reader_turn.opening(dict(f,**kw),[self.tea],layout="letter"))
        for style in ("正式", "请保留原文", "不要用问句", "开头用原句", "先写时间", "第三人称"):
            out, trace = arrange(f, style=style)
            self.assertIn(self.tea, out["body"])
            self.assertNotIn("pair",trace["reader"])
            self.assertFalse(trace["added_lead"])
            self.assertNotIn("？",out["body"])
        for rows in [[self.next,self.tea],[self.tea,self.tea],[self.tea,"还可以做什么？"]]:
            self.assertIsNone(reader_turn.opening(preview(*rows),rows,layout="feature"))

    def test_preserve_original_on_request_and_keep_the_rest(self):
        general = "本次活动旨在招募更多热爱广播的同学，丰富校园文化生活。"
        raw = "参加者可以自行选择收听的频道。"
        f = preview(general,raw)
        out, trace = arrange(f, style="保留原文")
        self.assertIn(general, out["body"])
        self.assertIn(raw, out["body"])
        self.assertFalse(trace["reader"]["removed"])
        self.assertFalse(trace["reader"]["featured"])

    def test_long_material_leaves_access_close_to_the_top(self):
        f = preview(self.tea, *(["老师还会用图卡展示不同产区的茶叶。"] * 15))
        out, trace = arrange(f)
        self.assertLess(trace["order"].index("时地"),2)
        self.assertIn(f["signup"],out["body"])

    def test_writer_losing_the_original_demonstrator_cannot_replace_it(self):
        f = preview(self.tea, self.next)
        req = dict(input=dict(facts=f),rules=[])
        before = deepcopy(req)
        safe = guided_draft.writer_input(req)
        self.assertEqual(req,before)
        self.assertIn("谁来示范", "".join(safe["rules"]))
        copy = draft(f)
        self.assertEqual(guided_draft.guard_copy(f,copy)[1], [])
        proposed = dict(copy,body=copy["body"].replace(self.tea,"大家拿起竹筅亲自打出茶沫。"))
        restored, fields = guided_draft.guard_copy(f, proposed)
        self.assertIn("body",fields)
        self.assertIn(self.tea,restored["body"])
        self.assertEqual(restored["poster"],copy["poster"])
        self.assertNotIn("亲自",restored["body"])
