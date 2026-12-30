"""Fresh prose may be edited. The source of a condition may not."""
from unittest import TestCase
from unittest.mock import patch
import json

from model import club_editor as club, copy_cards, editor, guided_draft


RULES=("先翻一翻这学期的笔记。每份笔记至少2张，最多5张。"
       "每幅作品必须署名。现场分享完全自愿。")
FACTS=dict(mode="预告",name="社团笔记征集",account="读书社",date="2033年3月9日",
           place="图文馆东厅",detail=RULES,signup="把作品交到小组邮箱。",confirmed=True)
GOOD={"title":"笔记征集｜翻回最有用的那页","poster":"纸页边的箭头",
      "summary":"翻开笔记，看看你怎样把那道题想明白。",
      "body":["你的笔记上，有没有反复改过的地方？","翻回那页笔记，沿着箭头再读下去。","@1"]}
JOB=dict(facts=FACTS,lineStrategy="campus",source="answers",answers=[],reader="club",layout="mobile")


def respond(job,raw):
    asked=editor.run(job)
    assert asked["state"]=="needs_answer",asked["state"]
    return {**job,"answers":job["answers"]+[dict(id=asked["task"]["id"],reply=raw)]}


class Protected(TestCase):
    def test_same_digits_wrong_rule(self):
        for s in ("每份笔记最多2张。","上交时不要写姓名。","照片至少5张。","笔记只收2张。",
                  "大家都得去分享。","大家需上台分享。","这学期的笔记可以不署名。","交完就能拿奖品。",
                  "参赛者可不带稿。","演讲不可以带稿。","PPT可以不用交。","音乐由工作人员准备。",
                  "5月7日决赛。","开赛后30分钟才到也能参加。","学校会采纳每条建议。","迟到照常入场。"):
            with self.subTest(s):
                self.assertTrue(club.check_line(s,"body",FACTS,""))

    def test_a_page_is_not_a_submission_quota(self):
        for s in ("哪一页笔记，改了又改？","一页笔记，哪一处改了又改？","改到什么程度，自己才读得懂？"):
            self.assertFalse(club.check_line(s,"body",FACTS,""),s)
        for s in ("请交一页笔记。","每人带上一页笔记。","限交一页笔记。"):
            self.assertTrue(club.check_line(s,"body",FACTS,""),s)
        f=dict(FACTS,name="不要做挑战",detail="对话中猜词，看看谁会说出这个词。")
        self.assertFalse(club.check_line("不要做挑战｜怎么接上下一句话","title",f,""))

    def test_shortening_cannot_remove_an_exception(self):
        self.assertEqual(copy_cards.precise("照片最少不低于2张最多不超过5张。"),("照片至少2张，最多5张。",))
        raw="每位参赛者请从自己的笔记中选出适合展示的页面，照片和扫描件都需要清晰完整；但未署名的作品不能参加评选。"
        self.assertEqual(copy_cards.precise(raw),(raw,))
        q="最少不低于2张最多不超过5页。"
        self.assertEqual(copy_cards.precise(q),(q,))

    def test_private_conditions_are_not_reused(self):
        f=club.public(dict(FACTS,detail=RULES+"\n内部电话 13800138000\n预算：场地费 32 元\n资料 https://invalid.test/\n备用地址 [已脱敏]"))
        self.assertEqual(f["detail"],RULES)
        self.assertTrue({"date","place","signup"}.isdisjoint(f))
        with self.assertRaises(ValueError):
            club.public(dict(FACTS,detail="内部电话 13800138000"))

    def test_roles_are_distinct(self):
        for mode,name,genre in [("预告","球社招新","招新"),("预告","演讲比赛","比赛"),("回顾","决赛","战报"),
                            ("回顾","开放排练","回顾"),("预告","提案讨论会","讨论"),
                            ("预告","每周书单","日常"),("预告","旧物征稿","征集"),("通知","闭馆","通知")]:
            self.assertEqual(club.genre(dict(FACTS,mode=mode,name=name,detail="读者交流。")),genre)

    def test_resolve_once_restore_and_read_back(self):
        cards=[copy_cards.Card("赛程",("首轮。","次轮。"),("首轮。","次轮。")),
               copy_cards.Card("",("自愿分享。",),("自愿分享。",))]
        log={}
        rows=copy_cards.resolve(["导语","@1","@1","自愿分享。","@77"],cards,log)
        self.assertEqual(rows,["导语","## 赛程","首轮。","次轮。","自愿分享。"])
        self.assertEqual(log["restoredCards"],[2])
        self.assertTrue(copy_cards.intact("\n".join(rows),cards))
        self.assertFalse(copy_cards.intact("次轮。\n首轮。\n自愿分享。",cards))

    def test_outcome_and_rule_both_retained(self):
        line="猜错就出局；否则继续猜。"
        f=dict(FACTS,detail="每位参与者抽取题卡。"+line)
        result=copy_cards.resolve([],copy_cards.build(f),{})
        self.assertIn(line,result)
        self.assertTrue(club.check_line("猜对就出局。","body",f,""))

    def test_recap_keeps_the_two_teams_and_the_result(self):
        game="蓝队以3比2战胜红队。"
        f=dict(FACTS,mode="回顾",detail="羽毛球决赛在体育馆举行。"+game)
        self.assertEqual(copy_cards.resolve([],copy_cards.build(f),{}),[game])
        for s in ("红队以3比2战胜蓝队。","以3比2战胜红队。","红队逆转。","赛后掌声雷动。","快来报名。"):
            self.assertTrue(club.check_line(s,"body",f,""),s)

    def test_plans_are_not_coverage(self):
        f=dict(FACTS,mode="回顾",detail="活动策划书。预计到场人数为五十人。届时将举行展览。")
        with self.assertRaisesRegex(ValueError,"现场记录"):
            editor.run(dict(JOB,facts=f))
        self.assertFalse(club.needs_record(dict(f,detail=f["detail"]+"当晚展出了读者手写的书签。")))
        self.assertFalse(club.needs_record(dict(f,mode="预告")))


class Revision(TestCase):
    def trial(self,replies,f=FACTS,style=""):
        log={}
        prompts=[]
        def answer(prompt):
            prompts.append(prompt)
            return replies[len(prompts)-1]
        data,cards=club.run(f,style,{},answer,log)
        return data,cards,log,prompts

    def test_one_pass_with_no_style_violation(self):
        d,cards,audit,prompts=self.trial([GOOD])
        self.assertEqual(len(prompts),1)
        self.assertIn("已核对的固定段",prompts[0])
        self.assertTrue(copy_cards.intact("\n".join(d["body"]),cards))
        self.assertFalse(audit["issues"])
        self.assertNotIn(FACTS["place"],prompts[0])
        self.assertNotIn(FACTS["signup"],prompts[0])

    def test_fix_cannot_touch_good_prose_or_change_rules(self):
        wrong="交完就能拿奖品。"
        new="翻开笔记，想一想当时为什么在旁边打了个星号。"
        d,cards,audit,prompts=self.trial([dict(GOOD,body=[GOOD["body"][0],wrong,"@1"]),
                   {"changes":{"p1":"动了原文。","p2":new,"p3":"每天发放礼物。","title":"改了题目。"}}])
        self.assertEqual(len(prompts),2)
        self.assertNotIn(wrong,prompts[1]+json.dumps(audit,ensure_ascii=False))
        self.assertEqual(audit["accepted"],["p2"])
        self.assertEqual(d["title"],GOOD["title"])
        self.assertEqual(d["body"][:2],[GOOD["body"][0],new])
        self.assertTrue(copy_cards.intact("\n".join(d["body"]),cards))

    def test_unusable_revision_leaves_all_other_fields_alone(self):
        for changes in (None,[],{"p2":23},{"p2":"只收2张。"},{"p2":GOOD["body"][0]}):
            d,cards,audit,prompts=self.trial([dict(GOOD,body=[GOOD["body"][0],"重磅来袭！"]),{"changes":changes}])
            self.assertEqual(audit["omitted"],["p2"])
            self.assertFalse(audit["accepted"])
            self.assertEqual(len(prompts),2)
            self.assertEqual(d["body"][0],GOOD["body"][0])
            self.assertTrue(copy_cards.intact("\n".join(d["body"]),cards))

    def test_neither_rejected_titles_nor_unsafe_extras_escape(self):
        bad="每人都要交5张。"
        d,_,_,_=self.trial([dict(GOOD,title_options=[bad,25],
                               details=[{"text":bad,"evidence":"笔记","after":"上文"}])])
        self.assertEqual(d["title_options"],[])
        self.assertEqual(d["details"],[])

    def test_failed_writer_does_not_trigger_a_series_of_retries(self):
        for v in (None,{},{"body":[3]},{"body":[]},{"body":["@1"]}):
            with self.assertRaises(ValueError):
                self.trial([v,{}])

    def test_respect_statement_style(self):
        d,_,audit,_=self.trial([GOOD,{"changes":{"p1":"翻开笔记，认认自己写过的字。"}}],style="全文不用问句")
        self.assertEqual(audit["accepted"],["p1"])
        self.assertNotIn("？","".join(d["body"]))

    def test_editor_answers_and_stale_replies(self):
        j=respond(JOB,GOOD)
        done=editor.run(j)
        self.assertEqual(done["state"],"ready")
        self.assertEqual(done["answered"],1)
        self.assertTrue(done["guidance"]["club"]["verified"])
        self.assertEqual(done["guidance"]["club"]["source"],"writer")
        for condition in ("每份笔记至少2张，最多5张。","每幅作品必须署名。","现场分享完全自愿。"):
            self.assertEqual(done["copy"]["body"].count(condition),1)
        with self.assertRaisesRegex(ValueError,"过期"):
            editor.run(dict(j,style="不问问题"))

    def test_editor_repairs_locally_even_when_layout_loses_a_condition(self):
        arrange=guided_draft.arrange
        j=respond(JOB,GOOD)
        def missing(*args,**kwargs):
            draft,log=arrange(*args,**kwargs)
            return dict(draft,body="你的笔记上，有没有反复改过的地方？"),log
        with patch.object(guided_draft,"arrange",missing):
            done=editor.run(j)
        self.assertTrue(done["guidance"]["club"]["restoredLayout"])
        self.assertTrue(done["guidance"]["club"]["verified"])

    def test_fixed_wording_and_short_notices_need_no_answer(self):
        for j in (dict(JOB,style="保留原句"),
                  dict(JOB,facts=dict(FACTS,mode="通知",detail="自习室调整到书屋，时间不变。"))):
            result=editor.run(j)
            self.assertNotEqual(result["state"],"needs_answer")
            self.assertEqual(result["answered"],0)
