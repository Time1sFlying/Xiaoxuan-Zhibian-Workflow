"""Unfamiliar activities, without private plans, network access or a live writer."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import hashlib
import json
import re
import xml.etree.ElementTree as ET

from model import (center, club_editor as club, club_prints, copy_cards, guided_draft, notice,
                   plan_review, poster, scene_art, visual, xiumi_flow)


def event(**extra):
    return dict(dict(name="手工集市",mode="预告",account="校园创意协会",date="2032年4月6日晚",
                place="图书馆北门",signup="填写报名表",detail="每人限报一项。\n3分钟内解开木扣，可获限量卡片。",
                confirmed=True,demo=True),**extra)


class PublicDetails(TestCase):
    def test_short_article_needs_every_card_but_no_filler(self):
        f=event()
        raw=dict(title="手工集市｜木扣挑战",summary="木扣挑战有时间限制。",poster="看看木扣的结构",body=["@1","@2"])
        calls=[]; audit={}
        def write(prompt):
            calls.append(prompt)
            return raw
        result,cards=club.run(f,"",{},write,audit)
        self.assertEqual((len(calls),len(cards),audit["paragraphs"]),(1,2,0))
        self.assertEqual(result["body"],f["detail"].splitlines())
        self.assertEqual(audit["composition"],"编排已核实原句")
        for changed in [dict(body=["@1"]),dict(body=["@1","@1","@2"]),dict(title=""),
                        dict(body=["@1","@2","敬请期待！"]),dict(summary=raw["title"]),dict(body=["@1","@4"])]:
            with self.subTest(changed=changed),self.assertRaises(ValueError):
                club.run(f,"",{},lambda _:dict(raw,**changed),{})
        with self.assertRaises(ValueError):
            club.run(dict(f,detail=f["detail"]+"\n桌上摆着各色棉线。"),"",{},write,{})

    def test_crew_does_not_become_a_call_for_spectators(self):
        duties="志愿者在大厅引路，给来访同学分发工具。"
        rule="提交问卷后不能修改。"
        f=event(name="模型展志愿者招募",detail=duties+"\n"+rule+"\n内部安排：组长周三开会。")
        checked=club.public(f)
        self.assertEqual(club.genre(checked),"志愿招募")
        self.assertTrue(club.check_line("模型展｜进门先选工具","title",checked,""))
        self.assertFalse(club.check_line("模型展志愿者招募｜在大厅分发工具","title",checked,""))
        cards=copy_cards.build(checked)
        self.assertTrue(copy_cards.intact(duties+"\n"+rule,cards))
        self.assertFalse(copy_cards.intact(rule,cards))
        self.assertFalse(copy_cards.intact(duties,cards))
        self.assertNotIn("组长",club.guide(checked,cards))

    def test_concrete_programme_and_entry_rules(self):
        menu="体验区有拓印、染布和木刻。"
        self.assertTrue(copy_cards._menu(menu))
        self.assertFalse(copy_cards._menu("体验区有三个项目。"))
        for mode in ("回顾","预告"):
            self.assertFalse(copy_cards.intact("欢迎入场。",copy_cards.build(event(mode=mode,detail=menu))))
        eligibility="参赛者必须出示保险证明。"
        cards=copy_cards.build(event(detail=eligibility))
        self.assertFalse(copy_cards.intact("参赛者出示证件。",cards))
        self.assertTrue(copy_cards.intact(eligibility,cards))

    def test_numbers_remain_attached_to_subjects(self):
        lines=["32名志愿者设计了六个关卡。","二楼有人制作桥梁模型。","体验区有模型、沙画和花灯。"]
        f=event(mode="回顾",detail="".join(lines))
        cards=copy_cards.build(f)
        self.assertTrue(copy_cards.intact("\n".join(lines),cards))
        for i in range(len(lines)):
            self.assertFalse(copy_cards.intact("\n".join(lines[:i]+lines[i+1:]),cards))
        self.assertTrue(any("奖项数量" in s for s in club.queries(event(mode="回顾",detail="比赛评出一等奖3名。"))))

    def test_recap_can_describe_a_work_but_cannot_assign_authorship(self):
        f=event(mode="回顾",detail="同学们排演了《云》。他们带走自己的木牌，还看了心率读数。")
        self.assertTrue(club.check_line("同学们选了《云》。","body",f,""))
        self.assertFalse(club.check_line("同学们排演了《云》。","body",f,""))
        self.assertTrue(club.check_line("同学们看着自己的心率读数。","summary",f,""))
        for sentence in ("看了心率读数。","同学们带走自己的木牌。"):
            self.assertFalse(club.check_line(sentence,"body",f,""))
        f["detail"]+="同学们看了各自的心率读数。"
        self.assertFalse(club.check_line("同学们看了自己的心率读数。","summary",f,""))

    def test_recap_flow_obeys_brief_before_defaults(self):
        f=event(mode="回顾")
        for style,use_time,top in [("",False,False),("时间地点放前面",False,True),("",True,True)]:
            blocks={"时地":[f["name"]],"正文1":["甲"],"正文2":["乙"]}
            plan=dict(sequence=["正文1","时地","正文2"])
            guided_draft._campus_details(f,blocks,plan,style,use_time)
            order=plan["sequence"]
            self.assertEqual(order.index("时地"),0 if top else 2)
            self.assertLess(order.index("正文1"),order.index("正文2"))
            self.assertEqual(plan["before"],list(zip(order,order[1:])))
            self.assertEqual(blocks["时地"],["**活动**　手工集市"])

    def test_access_is_not_always_registration(self):
        for route,enrol in [("服务站可用旧纸盒换绿植。",False),("凭卡入场。",False),
                             ("到服务站填写预约表。",True),("现场报名后领取。",True)]:
            f=event(signup=route)
            blocks={"报名":["## 原报名说明","**报名**　"+route]}
            guided_draft._campus_details(f,blocks,{},"",False)
            self.assertEqual("报名" in "".join(blocks["报名"]),enrol)
            self.assertIn(route,"".join(blocks["报名"]))


class NativeText(TestCase):
    def test_time_ranges_stay_intact(self):
        for s,lead in [("回校的同学们可在10:00—12:00到场。","回校的同学们"),
                       ("因假期安排，比赛由12:10—14:10推迟到14:30—16:30。","因假期安排，")]:
            index=xiumi_flow.split_index({"type":"paragraph"},s)
            self.assertEqual(index,len(lead))
            self.assertEqual(re.findall(r"\d\d:\d\d—\d\d:\d\d",s[index:]),re.findall(r"\d\d:\d\d—\d\d:\d\d",s))
        for s in ["如遇大雨，比赛由12:10—14:10推迟到14:30—16:30。","场次有10:20—11:30和12:00—13:15。"]:
            self.assertIsNone(xiumi_flow._programme_cut(s))

    def test_break_only_at_a_safe_existing_clause(self):
        s="可以在这里留言。\n也能带走卡片。"
        self.assertEqual(xiumi_flow._native_clause(s.replace("\n",""),s),s.index("\n"))
        for text in [s.replace("也能","不得"),s.replace("。",""),s.replace("\n",""),"来吧。\n记得带上耳机。"]:
            self.assertIsNone(xiumi_flow._native_clause(text.replace("\n",""),text))

    def test_notices_and_non_registration_qr_do_not_become_facts(self):
        def extract(rows):
            return center.extract("活动名称：青禾讲堂\n活动地点：小剧场\n"+rows,False,with_proof=True)
        for text in ("具体安排请关注社区宣传海报","辅导员通知","请关注讲座群通知"):
            f=extract("活动时间："+text)
            self.assertEqual(f["date"],"")
            self.assertIn("待定","".join(f["checks"]))
        self.assertEqual(extract("活动时间：4月9日18:00")["date"],"4月9日18:00")
        self.assertEqual(extract("参与方式：扫码收听本期音频。")["signup"],"")
        self.assertFalse(notice._other_scan("扫码查看详情并填写报名表。"))
        self.assertEqual(extract("报名方式\n\n请扫描二维码填写报名表。")["signup"],"请扫描二维码填写报名表。")

    def test_intro_skips_blanks_but_stops_at_end(self):
        lines=["木片拓印","","　","用小木片和软毛刷做一幅拓印。","另一项活动"]
        self.assertEqual(plan_review.selected_intro(lines,dict(line=1,end=4),with_line=True),(lines[3],4))
        self.assertIsNone(plan_review.selected_intro(lines,dict(line=1,end=3),with_line=True))
