"""Reuse safe markup in native Word, distinguish actual text from a design preview."""
from datetime import date
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from docx.enum.text import WD_BREAK
from model import center, editorial, guided_proof, participation, scene_art, section_copy, xiumi, xiumi_flow
from training.writing import condition_trials


class PhoneProof(TestCase):
    time={"type":"fact","label":"时间"}

    def test_time_separator_and_weekday_survive_on_the_same_line(self):
        for s,tail in [
            ("时间　2031 年 9 月 27 日（周六）14:00–15:00","（周六）14:00–15:00"),
            ("时间　2032年10月29日 17：40--19：00","17：40--19：00"),
            ("时间　2030年4月1日到2030年5月7日","2030年5月7日"),
            ("时间　2030年4月1日14:00-2030年4月1日19：00","2030年4月1日19：00"),
            ("时间　2032年3月至6月每周三、周四13:00","每周三、周四13:00")]:
            with self.subTest(s):
                at=xiumi_flow.split_index(self.time,s)
                self.assertIsNotNone(at)
                self.assertEqual(s[at:],tail)

    def test_no_fragments_inside_conditions_numbers_or_urls(self):
        for s in ("时间　7月10日", "时间　2030年3月8日（暂定）14:00—16:30",
                  "时间　2030年3月8日 14:00-16:30、20:00-21:00",
                  "时间　2030年3月8日 14:00-24:59", "时间　2030年3月8日 14:00-16:00（候补）"):
            self.assertIsNone(xiumi_flow.split_index(self.time,s))
        for s in ("凭证入场，https://example.invalid/stop。","联系人是小王，报名后等候通知。",
                  "请勿提前离场，如有特殊情况另行说明。","不要泄露学号，请务必保护同学信息。"):
            self.assertIsNone(xiumi_flow.split_index(dict(type="paragraph"),s))
        for k in ("notice","brand","subject","metadata"):
            self.assertIsNone(xiumi_flow.split_index(dict(type="paragraph",reading=k),"听你弹一首，看看今晚的月亮在哪儿。"))

    def test_dated_hours_keep_the_whole_slot_and_qualifier(self):
        body = {"type":"paragraph"}
        for row,day,slot in [
            (self.time,"时间　9月26日，","08:20–11:10"),
            (self.time,"时间　3月28日","晚间18：00至20：30"),
            (self.time,"时间　2033年11月7日","8:15——11:00（周一）"),
            (self.time,"时间　2030年7月8日（周一） ","9:00—11:30（如遇暴雨，顺延一天）"),
            (body,"体验方式：可于10月2日 ","09:20-11:40任意时间来参观。"),
            (body,"2032年8月13日（周五）","13：30至17：20，下午13：00开始签到（具体安排以邮件为准）。")]:
            with self.subTest(slot):
                self.assertEqual(xiumi_flow.split_index(row,day+"\n"+slot),len(day))
        for text in ("2031年1月3日09:00-11:30、13:30-17:00两场。",
                     "2031年1月3日09:00-11:30（暂定）。",
                     "2031年1月3日09:00-11:30（联系人见原文）。"):
            self.assertIsNone(xiumi_flow.split_index(body,text))

    def test_one_break_between_complete_passages(self):
        row = {"type":"paragraph"}
        first = "清晨到馆的同学跟着讲解员从最早的一批手抄本看起，记录下抄写者留下的页码和批注。"
        rest = ("午后大家在靠窗的长桌上试做小册子，老师展示了“留白，给图画一个家”这组装帧作品，"
                "第一次尝试的同学把棉线穿过书脊上预先打好的孔。活动结束前，每一组都把亲手装好的书放在展架上。")
        self.assertEqual(xiumi_flow.split_index(row,first+rest),len(first))
        for text in (first,first+rest.replace("”",""),"如果"+first+rest,
                     first+rest.replace("留白","https://example.invalid/book"),
                     first+rest+"（周六09:00–11:00，周日14:00–16:00，假日除外）。"):
            self.assertIsNone(xiumi_flow.split_index(row,text))
        self.assertIsNone(xiumi_flow.split_index(dict(row,reading="notice"),first+rest))

    def test_short_subjects_keep_predicates_and_units_together(self):
        row = {"type":"paragraph"}
        for subject,action in [("上午场、下午场","各有二十个体验名额。"),
                               ("乐器、声乐、舞蹈","可任选一项试听。"),
                               ("团体接力赛要求","在30分钟内完成五轮。"),
                               ("晨间和晚间两个场次\n","都可以现场借用器材。")]:
            self.assertEqual(xiumi_flow.split_index(row,subject+action),len(subject.strip()))
        for text in ("如果提前入场，就需要先签字。","只要交回卡片，就能领取纪念品。",
                     "甜品包含茶粉、可可粉和奶油。","合唱团和乐队都可以现场借用器材。"):
            self.assertIsNone(xiumi_flow.split_index(row,text))

    def test_runs_and_word_audit_only_join_recorded_pairs(self):
        doc=Document()
        doc.add_paragraph("走读课")
        p=doc.add_paragraph()
        p.add_run("时间　").bold=True
        p.add_run("2031年4月9日\n（周三）18：00—20：00").italic=True
        whole=p.text.replace("\n","")
        cut=xiumi_flow.split_index(self.time,p.text)
        self.assertTrue(xiumi_flow.split_paragraph(p,cut))
        a,b=doc.paragraphs[1:]
        self.assertEqual(a.text+b.text,whole)
        self.assertTrue(a.runs[0].bold)
        self.assertTrue(b.runs[0].italic)
        f=dict(name="走读课",date=whole.split("　")[1])
        def check(indices):
            buf=BytesIO()
            doc.save(buf)
            return guided_proof.word_checks(buf,f,{},"",continuation=indices)
        self.assertTrue(check([]))
        self.assertTrue(check([0]))
        self.assertTrue(check([1,2]))
        self.assertFalse(check([2]))
        b.runs[0].text="（周三）18：00—20：10"
        self.assertTrue(check([2]))

    def test_typed_breaks_untouched(self):
        d=Document()
        p=d.add_paragraph("明天")
        p.add_run().add_break(WD_BREAK.PAGE)
        p.add_run("下午")
        self.assertFalse(xiumi_flow.split_paragraph(p,2))
        self.assertEqual(len(d.paragraphs),1)

    def test_style_respects_subject_and_explicit_profile(self):
        data=dict(edition="letter",reader={})
        for label,title,detail in [
          ("brew","咖啡品鉴","手冲咖啡"),("joint","拼装拱桥","木构手作"),
          ("track","院系运动会","短跑"),("film","本月联谊","集体观看《短片》并交流。")]:
            self.assertEqual(xiumi.recommend(dict(name=title,detail=detail,account="读书社"),data)[0],label)
        self.assertEqual(xiumi.recommend(dict(name="咖啡品鉴"),dict(data,reader=dict(xiumiStyle="post")))[0],"post")

    def test_art_requires_actions_not_a_club_name(self):
        def pick(value):
            return scene_art.match(dict(name="摄影与篮球社",mode="预告",detail=value))
        for key,good,bad in [
          ("portraitlight","人像摄影的构图与光线。","构图课只谈风景，不拍人像。"),
          ("halfcourt","篮球赛可以组队参赛。如遇下雨将另行通知。","室内篮球赛可以组队参赛。"),
          ("cineclub","观看影片，映后交流观影感想。","线上观影，有映后交流。"),
          ("bookstack","图书馆专栏供读者借阅。","图书馆只有电子书可以借阅。")]:
            self.assertEqual(pick(good),key)
            self.assertFalse(pick(bad))
        self.assertFalse(pick("篮球联赛组队报名，时间另行通知。"))
        self.assertFalse(pick("篮球赛可以组队参赛。如遇下雨将另行通知。场地待定。"))


class Intake(TestCase):
    def test_members_choose_one_part_without_leaking_the_others(self):
        text=("读书月总方案\n主办方：校园读书社\n一、活动主题方案一：旧书展\n图书馆推出科幻小说系列专栏供师生借阅。\n"
              "时间：2031年2月6日\n地点：图书馆一楼\n活动主题方案二：社刊征稿\n报名方式：填写活动表\n地点：学生中心北厅")
        with patch.object(center,"ask",side_effect=AssertionError("unexpected network")):
            r=center.extract(text,True,with_proof=True)
            self.assertFalse(any(r[k] for k in center.FIELDS))
            self.assertEqual([(p['line'],p['end']) for p in r['proof']['parts']],[(3,6),(7,9)])
            a=center.extract(text,True,with_proof=True,part=3)
            b=center.extract(text,True,with_proof=True,part=7)
            self.assertEqual((a['name'],a['place'],a['signup']),("旧书展","图书馆一楼",""))
            self.assertIn("科幻小说",a['detail'])
            self.assertEqual((b['name'],b['date'],b['detail']),("社刊征稿","",""))
            self.assertEqual(next(t['line'] for t in b['proof']['locations'] if t['field']=='place'),9)
            for part in (4,-1,True,"3"):
                with self.assertRaises(ValueError):
                    center.extract(text,False,part=part)

    def test_ordinary_titles_and_toc_do_not_become_choices(self):
        text="一、活动一：推荐书单……5\n二、活动二：借阅活动……6\n活动名称：书社聚会\n地点：图书馆门口"
        self.assertNotIn("parts",center.extract(text,False,with_proof=True)["proof"])

    def test_registration_is_not_an_exam_time(self):
        text=("时间：2030年6月3日13:00～3:00\n考试内容：基础知识和口语题。\n五、活动流程\n"
              "1. 报名时间：5月3日～6月1日，报名方式：加入QQ群后填写登记表\n"
              "2. 考试时间：6月3日13:00～15:00\n3. 监考人员提前入场。")
        a=center.extract(text,False,with_proof=True)
        self.assertEqual((a["signup"],a["deadline"],a["date"]),("加入QQ群后填写登记表","6月1日",""))
        self.assertEqual(a["detail"],"基础知识和口语题。")
        self.assertIn("群入口","".join(a["checks"]))
        self.assertEqual([r["line"] for r in a["proof"]["locations"] if r["field"]=="date"],[1,5])
        for bad in ("加入QQ群1234567填写登记表","请联系工作人员提交","加微信申请","提交至例子@example.invalid"):
            self.assertFalse(center.extract(text.replace(a["signup"],bad),False)["signup"])

    def test_competing_and_provisional_windows(self):
        start="报名时间：2030年5月1日—2030年5月9日"
        for text in (start+"\n报名时间：6月8日",start+"（暂定）",start+"\n（时间可能调整）",
                     "报名时间：5月1日至9日"):
            self.assertEqual(center.extract(text,False)["deadline"],"")
        self.assertFalse(center.extract("报名方式：短信发送给某同学［联络信息略］。",False)["signup"])

    def test_mixed_run_sheet_with_no_fake_capacity(self):
        text=("活动名称：人像摄影课\n一、活动简介.......2\n一、活动简介\n课程讲解人像构图，现场互动答疑。\n"
              "预计人数：九人\n五、活动流程\n1.工作人员维持观影环境安静。")
        with patch.object(center,"ask",side_effect=AssertionError):
            r=center.extract(text,True,with_proof=True)
        self.assertEqual(r["detail"],"课程讲解人像构图，现场互动答疑。")
        self.assertFalse(r["audience"] or r["signup"])
        self.assertIn("出入","".join(r["checks"]))
        self.assertEqual(next(t["line"] for t in r["proof"]["locations"] if t["field"]=="detail"),3)

    def test_archive_uses_both_explicit_endpoints(self):
        test=lambda s:editorial.is_past(dict(mode="预告",date=s),date(2032,7,1))
        self.assertTrue(test("2031年2月3日16:00-2031年2月3日17:00"))
        self.assertTrue(test("2031年2 月 3日 — 2032 年6 月 30 日"))
        for text in ("2031年2月3日至2032年7月1日","2031年2月3日至7月2日","2031年3月2日—2031年2月2日",
                     "2030年2月30日-2030年3月8日"):
            self.assertFalse(test(text))


class QualityChecks(TestCase):
    def test_prompts_for_new_material(self):
        for text,name in [("征集作品须为投稿者原创","submission"),("课上讲授拍摄","talk"),
                          ("开球后换替补","team"),("集体观看电影","screening"),("专栏供大家借阅","shelf")]:
            self.assertEqual(section_copy.lesson(text)[0],name)
            self.assertGreater(len(section_copy.instruct(text)),1)
        self.assertIn("每人限投三张。",section_copy.locked("看一下自己的相册。每人限投三张。"))

    def test_claims_are_scoped_to_their_condition(self):
        for evidence,wrong in [
            ("可自备颜料。","务必自备颜料。"),("冒雨到场可领雨衣。","到场就送雨衣。"),
            ("举手后可以发言。","不用报名也能体验。"),("参赛队员预计四十人。","参赛队员限额四十人。"),
            ("不扣分。","答错扣分。"),("老师演示测光。","现场实操测光。")]:
            self.assertFalse(participation.promise_issue(evidence,evidence))
            self.assertTrue(participation.promise_issue(wrong,evidence),wrong)
        self.assertFalse(participation.promise_issue("附加题答错扣分吗？","附加题答错不扣分。"))

    def test_both_controls_on_the_live_editor_path(self):
        with patch.object(center,"ask",side_effect=AssertionError()):
            failures=[r["label"] for r in condition_trials.evaluate() if not condition_trials.passed(r)]
        self.assertFalse(failures,failures)


class FirstPass(TestCase):
    def test_optional_material_has_only_offsets_and_public_roles(self):
        import json
        text=("🍵我们特举办“周末小茶会”。\n时间：周末\n活动内容：介绍红茶和绿茶。\n"
              "名额有限，请尽早报名。未成功报名的同学也可以参观茶具展览。\n"
              "1、运动员必须在比赛开始前20分钟签到。迟到15分钟按弃权处理；\n2、裁判提前30分钟签到。\n"
              "3、工作人员提前50分钟签到。\n4、运动员需要签到，联系人小王。\n"
              "5、如遇大雨，活动时间另行通知。")
        r=center.extract(text,False,with_proof=True)
        self.assertFalse(r["name"])
        self.assertNotIn("参观茶具",r["detail"])
        self.assertNotIn("参观茶具",json.dumps(r["proof"],ensure_ascii=False))
        rows=r["proof"]["supplements"]
        fragments=[text.splitlines()[x['line']-1].encode('utf-16-le')[
            2*x['left']:2*x['right']].decode('utf-16-le') for x in rows]
        self.assertEqual(fragments,["周末小茶会","未成功报名的同学也可以参观茶具展览。",
                                    "运动员必须在比赛开始前20分钟签到。迟到15分钟按弃权处理；",
                                    "如遇大雨，活动时间另行通知。"])
        self.assertNotIn("supplements",center.extract(text+"\n时间：下周",False,with_proof=True)['proof'])
        pair="活动一：茶会\n未成功报名也能旁听。\n活动二：点心会\n如遇大雨，活动时间另行通知。"
        self.assertNotIn("supplements",center.extract(pair,False,with_proof=True)['proof'])
        self.assertEqual([r["line"] for r in center.extract(pair,False,part=3,with_proof=True)
                          ["proof"]["supplements"]],[4])

    def test_missing_or_duplicate_supplements(self):
        for text in ("我们特举办“周末小茶会”。我们将举办“下午茶会”。",
                     "去年我们举办“下午茶会”。", "活动内容：未预约者仍可看展。\n未预约者仍可看展。",
                     "组织单位：某学院学生会\n主办方：主办单位", "承办方：学生联合会",
                     "志愿者到场签到。","内部安排：\n如遇大雨，另行通知。","如遇大雨，活动时间另行通知，请联系老师。"):
            self.assertNotIn("supplements",center.extract(text,False,with_proof=True)['proof'],text)

    def test_unambiguous_deadline_and_calendar(self):
        base="报名时间："
        for s in ("5月4日～4月3日","12月31日到1月2日","2月30日至3月4日",
                  "4月5日14:00—4月5日13:30","4月5日23:70—4月6日"):
            self.assertFalse(center.extract(base+s,False)["deadline"])
        self.assertEqual(center.extract(base+"2031年12月31日至2032年1月2日",False)["deadline"],"2032年1月2日")
        text="报名方式：截止3月6日短信报名，发送至联系人［联络信息略］。"
        f=center.extract(text,False,with_proof=True)
        self.assertFalse(f["signup"])
        self.assertEqual(f["deadline"],"3月6日")
        self.assertFalse(center.extract(text+"\n（报名截止可能延长）",False)["deadline"])
        names="模型学院、旅行书院、动画学院、考古学院、电子科技学院、计算机与数据学院、美术学院、音乐学院、医学部、法学院的全体学生"
        self.assertEqual(center.extract("四、参加对象\n"+names,False)["audience"],names)
        self.assertFalse(center.extract("四、参加对象\n"+names+"，须私聊联系人",False)["audience"])

    def test_official_end_can_only_be_challenged(self):
        source="时间：2030年6月2日 19：00-2030年6月2日 21:10\n活动流程：\n1.19:00 开场\n2.20：30活动结束。"
        f=center.extract(source,False,with_proof=True)
        self.assertFalse(f['date'])
        self.assertTrue(any("结束时刻不同" in s for s in f["checks"]))
        refs=[r for r in f["proof"]["locations"] if r["field"]=="date"]
        self.assertTrue(all(r["conflict"] for r in refs))
        self.assertEqual([r['line'] for r in refs if r.get('partial')],[4])
        for alternative in ('21:10 活动结束。','20:30 工作人员提前离场。','20:30 第一场活动结束。'):
            self.assertTrue(center.extract(source.replace("20：30活动结束。",alternative),False)["date"])
        self.assertFalse(center.extract("2.20：30活动结束。",False)["date"])

    def test_intro_for_empty_running_order(self):
        source="活动简介：这是一次桌游晚会，社团将讲解游戏规则，随后分组。\n活动内容：\n（1）做好签到。\n（2）活动开始。"
        self.assertIn("分组",center.extract(source,False)['detail'])
        self.assertIn("提前",center.extract(source.replace("做好签到","必须提前十分钟签到"),False)['detail'])

    def test_numbered_competition_keeps_dates_and_entry_rules_and_omits_crew(self):
        from model import editor
        facts=dict(name="读书节——讲故事比赛",account="社团",mode="预告",date="2035年4月5日",
                   place="教学楼",signup="报名见通知",confirmed=True,demo=True,
                   detail="1、4月2日报名\n2、4月3日初赛\n3、4月5日决赛\n（三）参赛要求\n"
                          "1、参赛者可组队。\n2、准备故事原稿。\n3、每人限时3分钟。\n4、可携带讲稿。\n"
                          "5、参赛选手须签到，迟到10分钟视为弃权。\n6、工作人员提前布置会场。\n"
                          "7、评分标准\n①表达清楚；②声音洪亮。\n内部备注：值班信息。")
        for src in ("rules","answers"):
            job=dict(facts=facts,layout='mobile',reader="club",lineStrategy='sections',source=src,answers=[])
            got=editor.run(job)
            while got["state"]=="needs_answer":
                task=got["task"]
                if task["number"]==1:
                    self.assertIn("弃权",task["prompt"])
                    self.assertNotIn("布置会场",task["prompt"])
                job["answers"].append(dict(id=task["id"],reply={}))
                got=editor.run(job)
            body=got["copy"]["body"]
            for clause in ("4月2日报名","4月3日初赛","4月5日决赛","准备故事原稿","可携带讲稿",
                           "迟到10分钟视为弃权","①表达清楚；②声音洪亮"):
                self.assertEqual(body.count(clause),1,body)
            self.assertNotIn("布置会场",body)
            self.assertNotIn("值班信息",body)
            self.assertNotIn("要求：。",body)
            self.assertIn("讲故事比赛",got["copy"]["title"])


class ReplayedProposals(TestCase):
    def test_only_a_visual_preference_can_bypass_the_choice_check(self):
        from model import reader_line, claim_check
        evidence="放映影片，看看构图、光影与镜头语言。"
        for question in ("看电影时，你会先看人物，还是先看照在人物身上的光？",
                         "你先注意到背景还是人物？"):
            self.assertFalse(reader_line.changes_choice(question,evidence))
            self.assertTrue(reader_line.changes_choice(question,"到活动室借材料。"))
        for question in ("看电影时，你先看人物，还是先看光并领取礼物？",
                         "你想录屏还是上台？", "看光还是先去领取器材？"):
            self.assertTrue(reader_line.changes_choice(question,evidence))
        self.assertFalse(claim_check.issue("从一个镜头聊起",evidence))
        for s in ("从两个镜头聊起","赠送一个镜头","提交一个镜头","只放映一部影片"):
            self.assertTrue(claim_check.issue(s,evidence))
        self.assertTrue(claim_check.issue("从一个镜头聊起","聊聊电影。"))
        self.assertTrue(claim_check.issue("从一个镜头聊起","介绍镜头操作。"))

    def test_unknown_films_and_player_knowledge(self):
        class Examples:
            film="本次主题观影活动，影片有出色的镜头语言。"
            play="多人互动派对游戏，考验大家的观察能力。"
        self.assertEqual(section_copy.lesson(Examples.film)[0],"screening")
        self.assertIn("片名","".join(section_copy.instruct(Examples.film)))
        self.assertEqual(section_copy.lesson(Examples.play)[0],"play")
        self.assertNotIn("轮到你抽卡",section_copy.local("看一下。\n再抽到一张入场票。\n按时到场。"))

    def test_prize_heading_is_not_a_guarantee(self):
        raw="4、证书及奖品设置\n优胜者有机会抽取纪念品。"
        self.assertFalse(participation.promise_issue("## 证书及奖品设置",raw))
        self.assertTrue(participation.promise_issue("每人领取奖品。",raw))
        self.assertTrue(participation.promise_issue("## 奖品设置","只参观。"))

    def test_proposal_requires_an_explicit_excerpt(self):
        from training.writing.edition_book import public_proposal
        self.assertIsNone(public_proposal({"answers":[{"reply":{"title":"不应导出"}}]}))
        for invalid in (True, {"id":"hidden","title":"标题"}, {"title":"标题","body":["内部文字"]}):
            with self.assertRaises(ValueError):
                public_proposal({"proposal":invalid})
        public={"title":"一项提议","body":"只保留已核对部分"}
        self.assertEqual(public_proposal({"proposal":public}),public)


class CaptionGeneralization(TestCase):
    def test_two_forms_are_one_caption_with_their_scope_intact(self):
        common=[("赛程", ["5月2日初赛。","5月6日决赛。"])]
        pair="可以清唱也可以伴奏"
        forms=["表演时间为2至4分钟，"+pair+"。"]
        self.assertEqual(editorial._choice_caption(common+[("参赛要求",forms)]),pair)
        info=dict(name="校园声乐比赛",date="5月2日",place="音乐厅",signup="提交曲目")
        for caution in ("上述办法仅决赛适用。","以上选项只适用于声乐组。","初赛必须使用统一伴奏。",
                        "比赛形式暂定。","临时取消上述安排。","复赛要求另行通知。","原定安排已调整。"):
            with self.subTest(caution):
                groups=common+[("比赛要求",[pair+"。",caution])]
                output=editorial._contest_copy(info,groups)
                self.assertNotIn(pair,output["poster"])
                self.assertIn(pair,output["body"])
                self.assertIn(caution,output["body"])
        self.assertFalse(editorial._choice_caption([("比赛要求",forms+["可以合唱也可以独唱。"])]))
        self.assertFalse(editorial._choice_caption([("参赛要求",["参加决赛可以清唱也可以伴奏。"])]))

    def test_preserve_instructor_topic_and_complete_clause(self):
        rows=[("","将大家拍到的照片，挑出一张。"),("","由导师分享如何剪辑短片。")]
        self.assertEqual(editorial._caption_pick(rows,"周末交流会","交流"),"如何剪辑短片")
        self.assertEqual(editorial._caption_pick(rows[:1],"周末交流会","交流"),"交流")
        self.assertEqual(editorial._caption_pick(rows,"周末交流会","交流","分享临时取消。"),"交流")
        self.assertEqual(editorial._caption_pick([("","如果下雨，改在室内画画。")],"绘画","手绘"),"手绘")
        self.assertEqual(editorial._caption_pick([("","一起拼出一座桥。")],"木工","手作"),"一起拼出一座桥")

    def test_numbered_discussion_keeps_sharing_optional(self):
        from model import editor
        facts=dict(account="测试协会",name="校园提案交流会",date="2034年4月3日",place="报告厅",signup="填写表格",
                   mode="预告",confirmed=True,
                   detail="1、由主讲人介绍社团发展情况，激励大家积极参与。\n"
                          "2、邀请在场社员自愿分享对新校区的建议。\n"
                          "3、将收集到的小组建议，提交讨论。\n"
                          "4、由老师分享如何设计问卷。\n5、成员进行调查研究。")
        job=dict(facts=facts,source="rules",lineStrategy="sections",reader="club")
        c=editor.run(job)["copy"]
        self.assertIn("社员自愿分享",c["summary"])
        self.assertIn(c["summary"],c["body"])
        self.assertEqual(c["poster"].splitlines()[1],"如何设计问卷")
        self.assertNotIn("将收集到的小组建议",str(c["title_options"]))
        task=editor.run(dict(job,source="answers",answers=[]))["task"]
        self.assertIn("谁自愿发言",task["prompt"])

    def test_briefing_requires_an_explicit_lesson(self):
        from model import reader_caption
        item="讲座将讲解构图技巧、机位选择和景深控制，介绍常用器材。"
        f=dict(mode="预告",name="周末摄影",detail=item)
        self.assertEqual(reader_caption.briefing(f,[item]),("讲解构图技巧","讲座将讲解构图技巧、机位选择和景深控制。"))
        for detail in ("拟定"+item,"原定"+item,item+"现已取消。",item+"仅对工作人员开放。",item+"暂定。","无相关安排。"):
            self.assertEqual(reader_caption.briefing(dict(f,detail=detail),[item]),("",""))
        self.assertEqual(reader_caption.briefing(f,[]),("",""))
        self.assertEqual(reader_caption.briefing(dict(f,mode="回顾"),[item]),("",""))
