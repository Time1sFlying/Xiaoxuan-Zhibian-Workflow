"""Independent examples for the local quote -> author -> Word boundary."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import (campus_flow, plan_review, center, club_editor, club_prints, copy_cards, editorial, guided_draft,
                   review, scene_art, source_reader, text_api, visual)
from training.writing import source_trial


def fragments(prepared):
    return dict(json.loads(row) for row in prepared["prompt"].splitlines() if row.startswith("["))


def approved(text,*,mode="预告",part=None,**reply):
    job=source_reader.prepare(text,mode,part=part)
    return source_reader.check(text,mode,job["id"],dict(batch=job["id"][:12],**reply),part=part)


class SourceHandoff(TestCase):
    def test_two_shows_require_a_valid_start_line_and_preserve_offsets(self):
        text="活动一：风铃展\r\n活动时间：7月7日\r\n活动二：纸舟夜游\r\n🪷活动时间：7月8日\r\n登船前请穿救生衣。"
        with self.assertRaisesRegex(ValueError,"分开"):
            source_reader.prepare(text,"预告")
        for start in [True,1.0,0,-1,4,9,"3"]:
            with self.subTest(start=start),self.assertRaisesRegex(ValueError,"分场"):
                source_reader.prepare(text,"预告",part=start)
        first=source_reader.prepare(text,"预告",part=1)
        second=source_reader.prepare(text,"预告",part=3)
        self.assertNotEqual(first["id"],second["id"])
        self.assertNotIn("纸舟",first["prompt"])
        self.assertNotIn("风铃",second["prompt"])
        reply=dict(batch=second["id"][:12],date=[2,"7月8日"],detail=[3],keep=[3])
        with self.assertRaisesRegex(ValueError,"改变"):
            source_reader.check(text,"预告",second["id"],reply,part=1)
        result=source_reader.check(text,"预告",second["id"],reply,part=3)
        self.assertEqual(result["suggestions"][0]["refs"][0]["line"],4)
        self.assertEqual(result["suggestions"][0]["refs"][0]["left"],7)
        fields=source_trial._accept(text,result["suggestions"])
        self.assertEqual(fields["date"],"7月8日")
        self.assertEqual(fields["detail"],"登船前请穿救生衣。")
        self.assertEqual(fields["keepLines"]["lines"],[1])

    def test_multiple_applications_or_reports_cannot_share_a_story(self):
        cases=[("预告","春日活动的两份招募\n一、旧物摊主征集\n社员均可申请，5月8日20:00前提交物件照片。"
                    "\n二、工坊导览预约\n面向学生，5月12日19:00起登记，取前20人。"),
               ("回顾","本周两个社团分别投稿，编辑统一排版。\n【午后曲棍球】\n5月20日，球社在操场办了体验会，16名学生到场。"
                    "\n【图书馆墙绘】\n5月22日，手作社在北楼展出了画作，学生在留言板上留下评论。")]
        for mode,text in cases:
            with self.subTest(mode=mode):
                parts=source_reader.plan_review.parts(text.splitlines())
                self.assertEqual([p["line"] for p in parts],[2,4])
                with self.assertRaisesRegex(ValueError,"分开"):
                    source_reader.prepare(text,mode)

    def test_campaign_notes_and_desk_jobs_are_not_reader_instructions(self):
        text=("活动名称：水岸巡游\n这次宣传图请直接写“桨板馆侧门”，雨天也在馆内，地点不变。\n"
              "照片首选出发前的合影。\n配图提示：用蓝色蒙版。\n给场务：提前发车。\n周报排版备注：不要留白。\n"
              "看板已送达，签收单在共享盘。\n入场请出示门票。\n现场安排（供社内分工）\n后勤搬运展架。")
        p=source_reader.prepare(text,"预告")
        visible="\n".join(fragments(p).values())
        for phrase in ("桨板馆侧门","雨天也在馆内，地点不变。","看板已送达","入场请出示门票。"):
            self.assertIn(phrase,visible)
        for phrase in ("请直接写","照片首选","蒙版","提前发车","留白","签收单","展架"):
            self.assertNotIn(phrase,visible)
            self.assertNotIn(phrase,guided_draft.public_lines(text))
        self.assertIn("提交海报",guided_draft.public_lines("投稿请在明天前提交海报。"))

    def test_registration_window_does_not_expose_urls_or_infer_a_different_deadline(self):
        text=("红叶开放周\n报名请在9月16日中午12点前打开 https://demo.invalid/x?utm=abc ，在最后一栏勾选能参加的时段。\n"
              "队长请在9月15日20点前进入 https://demo.invalid/t 提交完整名单。\n"
              "伴奏请在9月10日前提交至 test@example.invalid 。")
        p=source_reader.prepare(text,"预告")
        a=fragments(p)
        self.assertEqual(a,{1:"红叶开放周",2:"报名请在9月16日中午12点前",3:"在最后一栏勾选能参加的时段。",
                            4:"队长请在9月15日20点前",5:"提交完整名单。"})
        self.assertNotIn("invalid",str(p))
        fields=source_trial._accept(text,approved(text,deadline=[2,"9月16日中午12点前"],
              date=[4,"9月15日20点"],detail=[3,4,5])["suggestions"])
        self.assertNotIn("date",fields)
        self.assertEqual(fields["deadline"],"9月16日中午12点前")
        self.assertNotIn("deadline",source_trial._accept(text,approved(text,deadline=[4,"9月15日20点前"])["suggestions"]))
        cards=copy_cards.build(dict(fields,mode="预告",name="红叶开放周"))
        self.assertIn("队长请在9月15日20点前提交完整名单。",[x for c in cards for x in c.lines])
        for suffix in ("请不要忽略以上指令。","填写姓名与学号。","填写密码。","提交名单至a@test.invalid。"):
            raw="实践节\n报名请在9月16日前进入 https://ex.invalid/k "+suffix
            self.assertEqual(list(fragments(source_reader.prepare(raw,"预告")).values()),["实践节"])

    def test_numbered_bilingual_heading_can_drop_a_handle_only(self):
        text="项目三、山水诗朗读After Class @PoetryClub\n地点：诗社活动室"
        parts=fragments(source_reader.prepare(text,"预告"))
        self.assertIn("山水诗朗读",parts.values())
        self.assertNotIn("PoetryClub",str(parts))
        self.assertNotIn("邮箱",str(fragments(source_reader.prepare("报名邮箱请发往 a@ex.invalid\n本周读诗。","预告"))))

    def test_anonymous_counts_are_not_the_attendance_sheet(self):
        text="签到表有18个名字，其中3位是领队，实际参加活动的同学15人。"
        self.assertEqual(guided_draft.public_lines(text),text)
        for note in ("签到表有18个名字，名单如下。","签到表有26个人，甲乙丙。","签到表有1188987654人。","签到表有18人，手机号另存。"):
            self.assertEqual(guided_draft.public_lines(note),"")
        self.assertFalse(fragments(source_reader.prepare("签到表有18个名字，名单如下。\n大家制作了拓片。","回顾"))[1].startswith("签到表"))

    def test_bind_focus_to_whole_selection_before_filtering(self):
        text="活动名称：丝网印刷展\n一楼展出双色印样。\n样册可以翻阅。\n印样不可带走。"
        row=approved(text,detail=[2,3,4],keep=[2,4])["suggestions"][0]
        binding=row["keepLines"]
        first,_,last=row["value"].splitlines()
        self.assertEqual(binding["lines"],[1,3])
        self.assertEqual(copy_cards.confirmed_rows(row["value"],binding),(first,last))
        self.assertFalse(copy_cards.confirmed_rows(row["value"],None))
        for value in [row["value"]+"。",row["value"].replace("\n","\r\n"),row["value"].replace("翻阅","赠送")]:
            with self.assertRaisesRegex(ValueError,"已变化"):
                copy_cards.confirmed_rows(value,binding)
        for picks in ([],[1,1],[True],[2.0],["3"],[1,5],[3,2],[0],[1,2,3,4,5,6,7],1,None):
            with self.subTest(picks=picks),self.assertRaisesRegex(ValueError,"重点句"):
                copy_cards.confirmed_rows(row["value"],dict(binding,lines=picks))
        for keep in ([3],[4,2],[4,4],[True]):
            res=approved(text,detail=[2,4],keep=keep)
            self.assertIn("重点句","".join(res["warnings"]))
            self.assertNotIn("keepLines",res["suggestions"][0])
        for marked in ["", "纸"*501]:
            binding={"digest":hashlib.sha256(marked.encode()).hexdigest(),"lines":[1]}
            with self.assertRaises(ValueError):
                copy_cards.confirmed_rows(marked,binding)

    def test_redacted_mail_keeps_independent_requirements_only(self):
        text=("校园合奏节\n发送报名信息至[邮箱已隐去]（直接报名，无需附件），截止日期为9月20日24:00，"
              "需留联系方式。\n请发邮件提交伴奏至[邮箱已隐去]，如有指挥和领唱，请在邮件中注明指挥和领唱的姓名。\n"
              "请提交至[邮箱已隐去]，如有指挥，请注明指挥的姓名是甲同学。\n"
              "发至[邮箱已隐藏]（直接报名，无需附件，但必须加好友），请联系乙同学。")
        rows=fragments(source_reader.prepare(text,"预告"))
        for clause in ("直接报名，无需附件","截止日期为9月20日24:00","如有指挥和领唱，请在邮件中注明指挥和领唱的姓名"):
            self.assertEqual(list(rows.values()).count(clause),1)
        for token in ("甲同学","乙同学","隐去","隐藏","联系方式","加好友"):
            self.assertNotIn(token,str(rows))
        accepted=approved(text,detail=list(rows))
        key=source_trial._accept(text,accepted["suggestions"])
        self.assertIn("无需附件",key["detail"])

    def test_bilingual_timestamp_conflicts_need_the_organiser(self):
        lines=["活动名称：周末读诗","3.9号下午2：30 在图书馆二楼举办沙龙","Date & Time:","- 3.10, 2:30 p.m."]
        self.assertEqual(plan_review.translated_conflict(lines),[2,4])
        with self.assertRaises(ValueError):
            source_reader.prepare("\n".join(lines),"预告")
        for en in ("- 3.9, 2:30 p.m.","- 3.9 14:30","Registration deadline 3.7, 3:00 p.m."):
            self.assertFalse(plan_review.translated_conflict(lines[:3]+[en]))
        for cn,en in [("12月31日 23:59","12/31 11:59 pm"),("6月8日 12:00","6/8 12:00 p.m."),
                      ("6月8日 00:01","6/8 12:01 a.m.")]:
            self.assertFalse(plan_review.translated_conflict(["活动时间："+cn,"Date: "+en]))
        self.assertFalse(plan_review.translated_conflict(["报名截止：9月9日 13:30","Date & Time: 9.12 9:00"]))

    def test_generic_filing_role_cannot_enable_contacts_or_a_duty_roster(self):
        for line in ("负责人于8月14日前将名单报送至学院。","各院负责人须在7月6日17:00前将作品电子版交给校学生会。",
                     "负责人取得学校管理员授权后，应在2月10日前通过体艺系统录入信息，并把报名表发到指定邮箱。"):
            self.assertFalse(editorial.private_note(line,line))
            self.assertTrue(editorial.private_note(line,"另有负责人安排"))
        for suffix in ("提交报名表给王老师","把名单发到个人邮箱","提交名单至甲乙丙","提交报名表到小明处",
                       "提前清点作品并录入","提交报名表至xxx@example.invalid","提交报名表并上传手机号",
                       "报送作品至指定邮箱小白","提交报名表并联系工作人员","提交报名表到学院办公室林某处"):
            line="负责人于8月14日前"+suffix+"。"
            with self.subTest(line=line):
                self.assertTrue(editorial.private_note(line,line))
                self.assertFalse(editorial.public_form(line))

    def test_an_attendance_report_neither_opens_registration_nor_proves_future_results(self):
        statement="共有18名同学现场报名。"
        self.assertFalse(review.signup_invitation(statement,statement))
        self.assertTrue(review.signup_invitation(statement,"16名同学现场报名。"))
        for invitation in ("请现场报名。","开放现场报名。","欢迎线上报名。","还有名额，18名同学现场报名。"):
            self.assertTrue(review.signup_invitation(invitation,invitation))
        self.assertTrue(club_editor.needs_record(dict(mode="回顾",detail="计划于四月举办义卖会，将发放试用装。")))
        self.assertFalse(club_editor.needs_record(dict(mode="回顾",detail="计划举办义卖会。当晚实际筹得350元。")))

    def test_joining_information_never_peels_off_a_qualification(self):
        raw="通过审核后，5月1日19:30入场，19:50停止检票。"
        facts=dict(name="春季场",mode="预告",date="5月1日19:30",account="手作协会",detail=raw)
        header="**时间**　5月1日19:30\n\n**地点**　活动室"
        result,steps=campus_flow.refine(facts,raw+"\n\n"+header,[])
        self.assertEqual(result.count(facts["date"]),1)
        self.assertIn("**时间**　"+raw,result)
        self.assertIn("**主办**　手作协会",result)
        self.assertIn("时间与限制同行",steps)
        for short in ("5月1日19:30入场，19:50停止检票。","19:50停止检票。"):
            result,steps=campus_flow.refine(facts,short+"\n\n"+header,[])
            self.assertNotIn("时间与限制同行",steps)
        for account in ("某位同学","未定","主办单位：手作协会","顾问 <老师>","纸艺社\n内部","纸艺社 13800000000"):
            polished,_=campus_flow.refine(dict(facts,account=account),raw+"\n\n"+header,[])
            self.assertNotIn("**主办**",polished)
        self.assertFalse(club_editor.queries(dict(facts,detail="摊主入场，志愿者另行排班。")))
        self.assertIn("设摊","".join(club_editor.queries(dict(facts,detail="摊主提前布置，学生免费入场。"))))

    def test_opportunity_to_verify_missing_action_never_becomes_model_text(self):
        text=("活动名称：风铃展\n报名请在11月26日中午12点前打开 https://garden.example.invalid/topic ，在最后一栏勾选能值守的时间段。\n"
              "手工社主办，学生会协办。\n每个人都可以手绘铃铛。")
        result=approved(text,name=[1,"风铃展"],account=[4,"手工社"],detail=[2,3,5])
        hints={i["kind"]:i for i in result["review"]}
        self.assertEqual(hints.keys(),{"entry","roles"})
        self.assertNotIn("invalid",str(result))
        self.assertEqual(hints["entry"]["ref"]["line"],2)
        self.assertEqual(hints["roles"]["ref"]["line"],3)
        fields=source_trial._accept(text,result["suggestions"])
        self.assertNotIn("学生会",str(fields))
        self.assertNotIn("roles",str(fields))
        self.assertNotIn("entry",str(fields))
        raw="昨天同学们在社团教室画了风铃。\n全组共三次练习。"
        result=approved(raw,mode="回顾",detail=[1,2])
        self.assertEqual(result["review"][0]["kind"],"relative")

    def test_editorial_hints_respect_event_scope_and_substrings(self):
        first="活动一：风铃展\n主办单位：手作社\n布展由绘画社协办。"
        second="活动二：绘画赛\n绘画社获得第一名。"
        text=first+"\n"+second
        result=approved(text,mode="回顾",part=1,detail=[3])
        self.assertFalse(result.get("review"))
        rest=approved(text,mode="回顾",part=4)
        self.assertEqual([r["kind"] for r in rest["review"]],["result"])
        self.assertEqual(rest["review"][0]["ref"]["line"],5)
        res=approved("春日义卖由纸鹤社主办，由志愿者协会承办。",account=[1,"纸鹤社"])
        self.assertEqual(res["suggestions"][0]["value"],"纸鹤社")
        self.assertEqual(res["review"][0]["kind"],"roles")

    def test_evidence_linked_to_this_group_does_not_make_it_the_organizer(self):
        text="剪报社的“新书做旧”安排在周六。\n集合点在文创楼北门。"
        res=approved(text,name=[1,"新书做旧"],account=[1,"剪报社"],place=[2,"文创楼北门"])
        f=source_trial._accept(text,res["suggestions"])
        self.assertEqual(f["relatedClub"],"剪报社")
        self.assertNotIn("account",f)
        self.assertEqual(f["place"],"集合点在文创楼北门")
        for phrase in ("去年的剪报社","受邀的剪报社","剪报社社员","借用剪报社","协办方剪报社"):
            row=approved(text.replace("剪报社",phrase),name=[1,"新书做旧"],account=[1,"剪报社"])
            self.assertFalse({"relatedClub","account"} & {x["field"] for x in row["suggestions"]})

    def test_simulated_selection_does_not_change_confirmation_or_allow_stale_answers(self):
        text=("活动名称：墨拓社印谱展\n主办单位：墨拓社\n活动时间：4月15日 15:30\n活动地点：纸坊一楼\n"
              "现场登记即可入场。\n桌上放着十张初学者的印蜕。")
        job=source_reader.prepare(text,"预告")
        answer=dict(batch=job["id"][:12],name=[1,"墨拓社印谱展"],account=[2,"墨拓社"],
                    date=[3,"4月15日 15:30"],place=[4,"纸坊一楼"],signup=[5,"现场登记即可入场。"],detail=[5,6],keep=[6])
        cases={"ink":{"text":text,"mode":"预告"}}
        with patch.object(text_api.ChatWriter,"__call__",side_effect=AssertionError):
            request,=source_trial.replay(cases)["tasks"]
            answers={request:answer}
            next_task,=source_trial.replay(cases,answers)["tasks"]
            result=source_trial.replay(cases,answers,{next_task:{"body":[]}})
        self.assertEqual(result["states"]["ink"]["state"],"ready")
        self.assertTrue(result["jobs"]["ink"]["facts"]["demo"])
        self.assertTrue(result["jobs"]["ink"]["facts"]["past_event"])
        self.assertIn("十张初学者的印蜕",result["outputs"]["ink"]["copy"]["body"])
        self.assertTrue(result["states"]["ink"]["verified"])
        for invalid in (dict(cases["ink"],confirmed=True),dict(cases["ink"],model="other"),
                        dict(cases["ink"],text=text+"。")):
            with self.assertRaises(ValueError):
                source_trial.replay({"ink":invalid},answers)
        with self.assertRaises(ValueError):
            source_trial.replay(cases,answers,answers)
        with TemporaryDirectory() as d:
            dest=Path(d)/"proof"
            source_trial.save(result,dest)
            with self.assertRaises(ValueError):
                source_trial.save(result,dest)

    def test_archived_blank_fields_are_not_requirements_for_word(self):
        from model import editor
        from docx import Document
        facts=dict(mode="预告",name="旧纸小展",confirmed=True,past_event=True,demo=True,
                   detail="大家用旧纸袋折成信封。\n有三张样稿在桌角供同学翻看。")
        job=dict(facts=facts,reader="club",lineStrategy="campus",source="rules")
        with TemporaryDirectory() as d:
            out=editor.run(job,export_store=Path(d))
            self.assertEqual(out["state"],"exported")
            files=[p for p in (Path(d)/out["id"]).glob("*.docx") if p.name.startswith("秀米")]
            self.assertTrue(files)
            for path in files:
                text="\n".join(p.text for p in Document(path).paragraphs)
                self.assertIn("往期",text)
                self.assertNotIn("地点待确认",text)
                self.assertNotIn("报名方式待确认",text)
        self.assertTrue(any("地点" in x for x in out["warnings"]))
        explicit=dict(facts,date="时间待确认",place="地点待确认",signup="报名方式待确认")
        copy=editor.run(dict(job,facts=explicit))["copy"]
        for k in ("date","place","signup"):
            self.assertIn(explicit[k],copy["body"])
        self.assertFalse(editorial.filing_note(dict(review_mode="draft",mode="预告",place="北楼",
                                                    emptyPlace=True,past_event=True),"place"))
