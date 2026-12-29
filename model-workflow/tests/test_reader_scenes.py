"""Realistic but fictional editing cases. Keep reader choice, access and role distinct."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
import json

from model import center, drafts, editorial, guidance, guided_draft, participation
from model import reader_copy, reader_line, studio


def case(text, **kw):
    f=dict(name="工作室开放日",account="校园美术社",mode="预告",detail=text,event_id="trial",
           confirmed=True,place="青禾楼 207 室",date="2031 年 3 月 5 日下午",demo=True,
           signup="提交工作室申请表，凭回信入场。",credits={})
    return dict(f,**kw)


def local(f,style=""):
    safe=guided_draft.public_material(f)
    draft=drafts.normalize(safe,dict(body=drafts.local_body(safe)),[])
    return guided_draft.arrange(f,draft,style=style,material_layout="feature")


class ReaderScenes(TestCase):
    def test_explicit_pair_travels_together_and_the_poster_can_name_one_action(self):
        intro="本次体验活动分为两个环节。"
        a="第一环节是把灯谜写在长纸条上。"
        b="第二环节是将纸条挂在门边。"
        f=case(intro+a+b+"谜底留到最后再写。")
        ready="先把灯谜写在长纸条上，再将纸条挂在门边。"
        copy,_=local(f)
        self.assertEqual(copy["summary"],ready)
        self.assertEqual(copy["body"].count(ready),1)
        self.assertIn("谜底留到最后再写。",copy["body"])
        self.assertEqual(copy["poster"].splitlines()[1],"把灯谜写在长纸条上")
        for style in ("正式，第三人称。","不要改写"):
            draft,_=local(f,style)
            self.assertNotIn(ready,draft["body"]+draft["summary"])
            self.assertIn(a,draft["body"])
        group=[intro,a,b]
        for detail in [intro+a+"\n"+b, intro+a+b+"第三环节是取走纸条。", intro+a+b+"顺序不限。",
                       intro+a+b+"两个环节同时开放。", intro+a+b+"任选其一。"]:
            self.assertFalse(reader_copy.linked_steps(case(detail),group)[1])
        self.assertFalse(reader_copy.linked_steps(dict(f,required=["在门边"]),group)[1])
        for next_step in ("第二环节是由社员把纸条挂在门边。","第二环节是老师来示范打结。","第二环节是可以选一条带走。"):
            self.assertFalse(reader_copy.linked_steps(case(intro+a+next_step),[intro,a,next_step])[1])

    def test_keep_both_roles_and_the_destination(self):
        a="本次活动采用两人合作的方式。"
        b="两人中的一人用棉线缝出路线，另一人给沿途建筑取名。"
        c="缝好的布片会留在展厅。"
        draft,_=local(case(a+b+c))
        self.assertIn("两人一组。一人用棉线缝出路线，另一人给沿途建筑取名。",draft["body"])
        self.assertIn(c,draft["body"])
        self.assertFalse(reader_copy.shared_work(case(a+b+"也可以单人完成。"),[a,b])[1])
        self.assertFalse(reader_copy.shared_work(case(a+b,required=[b]),[a,b])[1])

    def test_demonstration_and_measurement_preserve_the_specific_actor(self):
        s="修复组的老师将进行固定画芯的现场演示。"
        t="画框和工具都不能触碰。"
        draft,_=local(case(s+t))
        self.assertIn("修复组的老师将现场演示固定画芯。",draft["body"])
        self.assertIn(t,draft["body"])
        self.assertNotIn("你可以固定",draft["body"])
        for word in ("原定","如果","请","第二场由","有可能"):
            self.assertEqual(reader_copy.familiar(case(word+s),word+s),word+s)
        a="植物组的同学对长椅旁的树种进行了核对。"
        b="其中一棵的树种还没确定。"
        copy,_=local(case(a+b,mode="回顾",signup=""))
        self.assertIn("植物组的同学核对了长椅旁的树种。",copy["body"])
        self.assertIn(b,copy["body"])
        self.assertEqual(reader_copy.retrospect(case(a,mode="回顾",required=["树种"]),a),a)

    def test_beginner_limits_must_accompany_a_choice(self):
        a="参加者可以在两条白线中选一条完成练习。"
        b="初次穿轮滑鞋的同学只走平路。"
        draft,_=local(case(a+b+"请自带护具。"))
        self.assertEqual(draft["summary"],a+b)
        self.assertIn(b,draft["body"])
        self.assertNotIn("你可以",draft["body"])
        self.assertNotIn("选一条",draft["poster"])

    def test_do_not_break_short_episodes_with_the_address(self):
        s="活动开始后，参加者可自由选择一首小诗进行朗读。读完以后，和同桌互换书签。"
        f=case(s)
        copy,trace=local(f)
        self.assertEqual(trace["order"],["正文1","时地","报名"])
        self.assertIn("开场后，你可以自己挑一首小诗来朗读。",copy["body"])
        self.assertEqual(copy["summary"],"开场后，你可以自己挑一首小诗来朗读。")
        self.assertLess(copy["body"].index("互换"),copy["body"].index(f["date"]))
        for item in ("date","place","signup","name"):
            self.assertEqual(copy["body"].count(f[item]),1)

    def test_original_formal_and_urgent_requests(self):
        s="参加者可自行选择一张作品进行临摹。可只来参观。"
        for style in ("保留原文","不要改写","正式，第三人称"):
            d,_=local(case(s),style)
            self.assertIn(s.split("。")[0],d["body"])
            self.assertNotIn("你可以",d["body"])
        f=case(s)
        for copy in (local(f,"开头先写时间")[0],local(dict(f,deadline="周三中午"))[0],
                     local(dict(f,signup="无需报名，直接到场。"))[0]):
            self.assertLess(copy["body"].index(f["date"]),copy["body"].index("作品"))

    def test_remove_only_matched_outline_keep_permission(self):
        frame="本次活动分为两个环节。"
        steps="第一环节，社员读稿。第二环节，由社员把稿子交给编辑。"
        f=case(frame+steps)
        copy,_=local(f)
        self.assertNotIn("两个环节",copy["body"])
        self.assertIn("社员读稿。",copy["body"])
        self.assertIn("社员会把稿子交给编辑。",copy["body"])
        for material in (frame,frame+"可以自行选择一个环节。",frame+"第一环节，社员审稿。"):
            self.assertIn(frame,local(case(material))[0]["body"])
        for phrase in ["参加者可自行选择一份材料，须带回宿舍。","参加者可选择一张照片进行临摹，限社员。",
                       "每人只可以选一张照片。","若同学们愿意，参加者可给作品署名。"]:
            self.assertEqual(reader_copy.familiar(case(phrase),phrase),phrase)

    def test_keep_linked_contrast_with_its_setup(self):
        a="同一卷胶片洗出两张照片。"
        b="一张留在室内，另一张放到太阳下。"
        c="把两张照片并排放好，看看窗台的颜色。"
        out,trace=local(case(a+b+c))
        self.assertEqual(out["summary"],a+b)
        self.assertIn(a+b,out["body"])
        self.assertLess(out["body"].index(a),out["body"].index(c))
        self.assertFalse(trace["reader"]["featured"])
        self.assertNotIn(c, str(out["title_options"]))

    def test_observer_not_operator(self):
        public="讲解员负责转动偏光片，观众不能操作。"
        f=case("两块偏光片叠在一起。转动上面的一块，比较两次看到的亮度。"+public)
        copy,trace=local(f)
        self.assertIn(public,copy["body"])
        self.assertFalse(trace["reader"]["featured"])
        self.assertNotIn("上面的一块",copy["summary"]+copy["poster"])
        self.assertLess(copy["body"].index("两块"),copy["body"].index("上面"))
        self.assertIn("讲解员转动上面的一块时，比较",copy["body"])
        row="拨动左边的旋钮，听听音量的变化。"
        self.assertEqual(reader_copy.observing(row,public),row)
        for extra in ("你来转动偏光片。","观众可以动手操作。","自己来试试。"):
            d,flags=guided_draft.guard_copy(f,dict(copy,body=copy["body"]+"\n"+extra))
            self.assertIn("body",flags,extra)
            self.assertNotIn(extra,d["body"])

    def test_do_not_drop_rights_because_another_section_contains_an_action(self):
        f=case("大家可以选一张旧照片。是否公开展出由本人决定。集体合影自愿参加。")
        first=drafts.normalize(f,dict(title="旧照片展",body="大家可以选一张旧照片。"),[])
        result,flags=guided_draft.guard_copy(f,first)
        self.assertIn("body",flags)
        self.assertIn("本人决定",result["body"])
        self.assertIn("合影自愿",result["body"])
        self.assertEqual(result["title"],"旧照片展")
        self.assertTrue(participation.issue("请大家留下合影。",f["detail"]))
        self.assertFalse(participation.issue("不要求每人都参加合影。",f["detail"]))
        self.assertFalse(participation.missing(f["detail"],"大家可以选一张旧照片。\n**是否公开展出由本人决定。**\n集体合影自愿参加。"))

    def test_viewing_one_process_can_coexist_with_a_hands_on_task(self):
        f="老师示范拆开机身，观众不能上手拆装。大家可以转动调焦环。"
        self.assertTrue(reader_line.changes_choice("你可以拆开机身。",f))
        self.assertFalse(reader_line.changes_choice("你可以转动调焦环。",f))
        self.assertFalse(participation.issue("观众不能操作机器。",f))

    def test_collect_a_final_public_permission_beside_cleanup(self):
        fields="1. 领一张卡片。\n2. 写下想说的话。\n3. 活动结束后合影自愿参加，工作人员清场。"
        f=case(fields)
        self.assertEqual(editorial.closing_notes(fields),["合影自愿参加。"])
        copy,_=local(f)
        self.assertEqual(copy["body"].count("合影自愿参加"),1)
        self.assertNotIn("清场",copy["body"])
        for phrase in ("内部安排，合影自愿。","志愿者合影自愿。","视天气情况，合影自愿。","合影自愿，须先确认授权。"):
            self.assertFalse(editorial.closing_notes("3. 活动结束后"+phrase),phrase)

    def test_one_set_of_verified_fields_even_when_a_writer_adds_formatting(self):
        f=case("把读到的句子留给下一个人。")
        raw=("## "+f["date"]+"\n> **地点**　"+f["place"]+"\n> **报名方式**："+f["signup"]+
             "\n"+f["detail"]+"\n## 补充约定\n\n不要撕下书页。")
        draft=drafts.normalize(f,dict(body=raw),[])
        out,_=guided_draft.arrange(f,draft,authored=True)
        for key in ("date","place","signup"):
            self.assertEqual(out["body"].count(f[key]),1)
        self.assertIn("## 补充约定",out["body"])

    def test_model_prose_brief_skips_the_logistics_and_staff_notes(self):
        f=case("在墙上找一个最常出现的图案。作品是否公开由本人决定。\n内部备注：材料清点。")
        prompt=guided_draft.writing_brief(studio.request(f),"尽量直接。\n内部备注：另有联系表。")
        for private in ["另有联系表","材料清点",f["date"],f["place"],f["signup"]]:
            self.assertNotIn(private,prompt)
        self.assertIn("尽量直接",prompt)
        self.assertIn("作品是否公开由本人决定。",prompt)
        self.assertIsInstance(json.loads(prompt.split("输出结构\n")[1].split("\n材料")[0])["body"],list)

    def test_keep_existing_action_when_the_reviewer_just_drops_a_conjunction(self):
        s="编导组负责分镜和剪辑，摄影组负责拍摄现场。"
        packet=dict(blocks={"正文1":[s]},policy={"sample":s})
        log={}
        got=guidance.normalize_choices(packet,{"lead":s.replace("和","")},log)
        self.assertEqual(got["lead"],"")
        self.assertTrue(log["kept_source"])
        self.assertFalse(guidance.near_echo("想先了解哪个岗位？",[s]))

    def test_no_empty_descriptions_or_fictional_meeting(self):
        f=case("同学们带一张校园旧照来，交换拍照的故事。")
        for s in ("## 活动信息\n**时间**："+f["date"]+"\n> 活动地点："+f["place"],
                  "本次活动将于"+f["date"]+"在"+f["place"]+"举行。欢迎大家参加！",
                  "## 同学们的旧照\n请大家参加线下说明会。"):
            copy=drafts.normalize(f,dict(body=s),[])
            repaired,flags=guided_draft.guard_copy(f,copy)
            self.assertIn("body",flags,s)
            self.assertIn(f["detail"],repaired["body"])
        self.assertFalse(guided_draft.empty_article(f,f["detail"]))

    def test_short_notice_skips_paid_full_rewrite(self):
        writer=Mock(side_effect=AssertionError("must not send"))
        f=case("借阅柜改到走廊南侧。归还时段不变。",mode="通知")
        with TemporaryDirectory() as d:
            out=center.create(dict(facts=f,reader="club",guided=True),
                              store=Path(d),model_write=writer,reviewer=writer)
        writer.assert_not_called()
        self.assertIn("归还时段不变",out["copy"]["body"])
        self.assertNotIn("说明会",str(out["copy"]))

    def test_preserve_wording_without_running_any_writing_provider(self):
        writer=Mock(side_effect=AssertionError("must not send"))
        f=case("参与者可自行选一本书，交给讲解员。")
        with TemporaryDirectory() as d:
            out=center.create(dict(facts=f,reader='club',style="原句保留",guided=True),
                              store=Path(d),model_write=writer,reviewer=writer)
        writer.assert_not_called()
        self.assertIn(f["detail"],out["copy"]["body"])

    def test_unavailable_adapter_still_edits_public_prose_into_readable_copy(self):
        f=case("参与者可以自行选择一幅旧画进行临摹。也可以只来看。")
        with TemporaryDirectory() as d:
            info=center.create(dict(facts=f,reader="club",guided=True,localWriter=False),
                               store=Path(d),model_write=lambda _: "invalid")
        self.assertIn("你可以自己挑一幅旧画来临摹",info["copy"]["body"])
        self.assertEqual(info['guidance']['calls'],0)
        self.assertTrue(info['guidance']['interrupted'])
