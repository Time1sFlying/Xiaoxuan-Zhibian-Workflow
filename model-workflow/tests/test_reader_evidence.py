"""Regression checks from the copy trials. Facts belong with their role and scope."""
from unittest import TestCase
from model import reader_caption as captions, line_edit, drafts, guided_draft, reader_copy


def facts(detail,mode="预告",**changes):
    f=dict(name="纸上的一天", mode=mode, account="校园社团",confirmed=True,credits={},
           event_id="test",detail=detail,demo=True,place="文苑楼三楼",date="五月")
    if mode=="预告":
        f.update(signup="填表后以确认邮件为准。")
    return dict(f,**changes)


def arrange(f,style=""):
    raw=guided_draft.public_material(f)
    d=drafts.normalize(raw,dict(body=drafts.local_body(raw)),[])
    return guided_draft.arrange(f,d,material_layout="letter",style=style)[0]


class Evidence(TestCase):
    def test_group_choice_medium_and_substitute_claims(self):
        screening="遇雨改在礼堂观看比赛录像，活动时间不变。"
        self.assertTrue(line_edit.new_relation("下雨？去礼堂看比赛",screening,"预告"))
        self.assertFalse(line_edit.new_relation("下雨？去礼堂看比赛录像",screening,"预告"))
        deciding="每组从三条路线中选一条。"
        self.assertTrue(line_edit.new_relation("你选哪条路？",deciding,"预告"))
        self.assertFalse(line_edit.new_relation("你们组选哪条路？",deciding,"预告"))
        self.assertFalse(line_edit.caption("同一行字，换支笔再写一遍","给无声短片配音。","title","","预告"))

    def test_caption_needs_evidence_of_timing_and_state(self):
        parts="师傅示范怎样装好茶壶的提手。学生可以跟着轻敲桌面。"
        for s in ("师傅装好了茶壶的提手","师傅示范后轻敲桌面","轻敲桌面可以有没有？"):
            self.assertFalse(line_edit.caption(s,parts,"title","","预告"),s)
        self.assertFalse(line_edit.caption("还在掉色","纸角上还留有几滴颜色。","title","","回顾"))
        self.assertTrue(line_edit.new_relation("边上仍在漏水","纸的边上还有几滴水。","回顾"))
        self.assertTrue(line_edit.new_relation("铃响后开始听","听到铃响时记下方向。","预告"))
        self.assertFalse(line_edit.new_relation("铃响之后，看看纸角","铃响后，看看纸角。","预告"))
        self.assertFalse(line_edit.new_relation("师傅装好了提手","师傅装好了提手。","回顾"))
        self.assertEqual(line_edit.title_only("读诗会：风从哪里吹来？","读诗会","诗社"),"风从哪里吹来？")
        self.assertEqual(line_edit.title_only("听听：风从哪里吹来？","读诗会","诗社"),"听听：风从哪里吹来？")

    def test_when_the_subject_can_be_chosen_say_what_is_optional(self):
        row="开场后，参与者可自行选择一段无声短片进行配音。"
        f=facts(row)
        self.assertEqual(captions.source(f,[row],row,False)[0],"可自选一段无声短片配音")
        self.assertIn("可自选一段无声短片配音",arrange(f)["poster"])
        for x in ("若有余位，"+row,row[:-1]+"或只听。",row.replace("可自行","不可自行"),
                  row.replace("可自行","要先报名再"),row.replace("一段无声短片","一段短片或一张画")):
            self.assertNotEqual(captions.source(facts(x),[x],x,False)[0],"可自选一段无声短片配音")
        self.assertFalse(captions.scene(facts(row+"观众不能上手。"),[row])[0])

    def test_recap_shortening_only_for_complete_actions(self):
        row="社员们对两段录音进行了比较。"
        short="社员们比较了两段录音。"
        f=facts(row+"第一遍听鼓点，第二遍听脚步声。","回顾")
        self.assertEqual(reader_copy.familiar(f,row),short)
        self.assertIn(short,arrange(f)["body"])
        for style in ("正式公文","保留原文"):
            self.assertIn(row,arrange(f,style)["body"])
        for x in ("同学们对照片进行了检查，但结果未定。","老师对是否合影进行了讨论。",
                  "本来计划对录音进行检查。","社员们对“排练音轨”进行了测试。"):
            self.assertEqual(reader_copy.familiar(facts(x,"回顾"),x),x)
        self.assertEqual(reader_copy.familiar(dict(f,required=["两段录音"]),row),row)
        self.assertEqual(reader_copy.familiar(dict(f,mode="预告"),row),row)

    def test_new_action_even_when_the_character_is_in_the_name(self):
        body="每组从三条路线中选一条，沿途记录台阶。回到教室后，每组把记录标在同一张地图上。"
        for name in ("地图社","图画社"):
            for cap in ("选一条路线，画一张地图","画一张地图","一起画一张地图","再制作一张地图"):
                self.assertFalse(line_edit.caption(cap,name+"\n"+body,"poster","","预告"))
        self.assertFalse(line_edit.caption("画一张地图","绘本社\n把画册中的路线标在一张地图上。","title","","预告"))
        self.assertTrue(line_edit.caption("画一张地图","绘本社\n每组根据路线画一张地图。","title","","预告"))

    def test_extent_is_not_a_decorative_modifier(self):
        f=facts("并排放好两页旧报纸后，大家在一张上找到了半个邮戳，另一张上的纹路还看不清。","回顾")
        self.assertEqual(arrange(f)["poster"].splitlines()[1],"找到了半个邮戳")
        self.assertTrue(line_edit.caption("找到了半个邮戳",f["detail"],"poster","","回顾"))
        self.assertFalse(line_edit.caption("找到了邮戳",f["detail"],"poster","","回顾"))
        self.assertFalse(line_edit.caption("板边的线重合了","靠近板边的几条线刚好重合了。","title","","回顾"))
        self.assertFalse(captions.scene(f,["大家以为找到了半个邮戳。"])[0])

    def test_remove_a_redundant_outline_only_with_both_parts(self):
        first="活动采用现场演示与分桌实践相结合的方式。"
        a="社员先演示如何给纸页打孔。"
        b="每桌按顺序穿线。"
        for detail in (first+a,first+b,first+a+"每桌的练习可能取消。"):
            self.assertIn(first,arrange(facts(detail))["body"])
        self.assertNotIn(first,arrange(facts(first+a+b))["body"])
        fixed=facts(first+a+b,required=["分桌实践"])
        self.assertIn(first,reader_copy.clean(fixed,dict(body=fixed["detail"]),lambda *_:False)[0]["body"])

    def test_two_groups_with_one_shared_restriction(self):
        a="采编组负责跟队采访。"
        b="制作组负责剪辑与混音。"
        c="两组都需要参加周末的培训。仅限新闻系同学报名。"
        f=facts(a+b+c,name="校园电台招募")
        result=arrange(f)
        self.assertEqual(result["summary"],a+b)
        self.assertEqual(result["poster"].splitlines()[1],"采编组和制作组")
        for s in (a,b,"两组都需要参加周末的培训。","仅限新闻系同学报名。"):
            self.assertEqual(result["body"].count(s),1)
        for alt in ("制作组暂停招募。","暂不开放第二组。","另设直播组。","录音组负责后期。","只招采编组。"):
            self.assertIsNone(captions.twin_groups(dict(f,detail=a+b+alt),[a,b,alt]),alt)
        for alt in ("原采编组负责采访。","采编组负责采访，预计五月开始。"):
            self.assertIsNone(captions.twin_groups(dict(f,detail=alt+b),[alt,b]))

    def test_confirmed_venue_needs_exact_identity_or_unambiguous_area(self):
        s="因设备检修，报到地点移至南操场。"
        f=facts(s,"通知",place="南操场东门")
        self.assertEqual(captions.source(f,[s],s,False)[0],"报到地点改为南操场东门")
        for old,new in (("南操场","北操场"),("南操场","南操场或礼堂"),("南操场","南操场临时集合点"),
                        ("教室101","教室1011"),("南操场","南操场待定")):
            row=s.replace("南操场",old)
            self.assertFalse(captions.source(dict(f,detail=row,place=new),[row],row,False)[0])
        for row in ("若遇雨，报到地点移至南操场。","报到地点暂时移至南操场。","报到地点不改为南操场。"):
            self.assertFalse(captions.source(dict(f,detail=row),[row],row,False)[0])
        self.assertFalse(captions.source(dict(f,past_event=True),[s],s,False)[0])

    def test_two_steps_or_neither(self):
        a="首先，参与者可自行挑选一幅画放在桌上。"
        b="随后，老师会逐幅讲解。"
        out=arrange(facts(a+b))
        self.assertIn("你可以自己挑一幅画放在桌上。",out["body"])
        self.assertIn("老师会逐幅讲解。",out["body"])
        self.assertNotIn("随后",out["body"])
        self.assertNotIn("首先",out["summary"])
        for second in ("随后，作业仅限作者本人领取。","随后，老师会视情况开展演示。",""):
            self.assertEqual(reader_copy.familiar(facts(a+second),a),a)
        for style in ("保留原文","第三人称"):
            kept=arrange(facts(a+b),style)
            self.assertIn(a,kept["body"])
            self.assertIn(b,kept["body"])

    def test_verbatim_preserves_all_sentences_and_can_quote_a_public_action(self):
        a="每人选一本书，请同桌读给自己听。"
        b="活动中不录音。只有作者事先同意的作品才会在社刊上刊登。"
        out=arrange(facts("负责人确认签到表。"+a+b),"保留原文")
        self.assertIn(a+b,out["body"])
        self.assertEqual(out["poster"].splitlines()[1],"每人选一本书")
        self.assertEqual(out["summary"],a)
        self.assertNotIn("签到表",str(out))
        for row in ("若有余量，每人选一本书。","每人选一本书，或选择观摩。","每人选一本书，需在晚上交回。"):
            self.assertFalse(captions.verbatim(facts(row),[row])[0])

    def test_an_observation_does_not_assign_an_action_to_the_reader(self):
        source="两块偏光片叠在一起。讲解员负责转动偏光片，观众不能操作。"
        self.assertFalse(line_edit.caption("你把两块偏光片叠在一起",source,"title","","预告"))
        self.assertTrue(line_edit.caption("两块偏光片叠在一起",source,"title","","预告"))
        self.assertFalse(line_edit.caption("给桌上的回信卡封进信封","请把桌上的回信卡封进信封。","title","","预告"))

    def test_answer_a_concrete_question_in_the_correct_clause(self):
        q="帆布包要晾多久？"
        for text in ("晾干后带走帆布包。","活动共两小时。帆布包要晾干。","帆布包预计晾两小时。"):
            self.assertTrue(line_edit.unanswered(q,text))
            self.assertFalse(line_edit.caption(q,"印花工坊\n"+text,"title","","预告"))
        self.assertFalse(line_edit.unanswered(q,"帆布包要晾两小时。"))
        self.assertFalse(line_edit.unanswered("几条线刚好重合了","纸上有几条线刚好重合了。"))
        self.assertTrue(line_edit.unanswered("收件人由谁来抽签？","收件人由抽签决定。"))
        self.assertFalse(line_edit.unanswered("收件人由谁来抽签？","社员负责抽签决定收件人。"))
        self.assertTrue(line_edit.unanswered("桌边放几张图？","大家用两支笔在桌边画图。"))
        self.assertFalse(line_edit.unanswered("桌边放几张图？","桌边放两张图。"))
        self.assertFalse(line_edit.unanswered("两张图，你更喜欢哪一张？","桌边放两张图。"))
        self.assertTrue(line_edit.unanswered("何时通知？","周三活动结束，结果另行通知。"))
        self.assertFalse(line_edit.unanswered("何时通知？","报名结果周二通知。"))

    def test_model_cannot_repeat_short_event_name_as_the_only_caption(self):
        f=facts("社员先示范怎样调节琴弦。参加者可拨动琴弦听声音，但不得触碰琴轴。",name="琴社·听琴弦")
        base,f2,audit=line_edit.apply(line_edit.prepare(f,f["detail"],""),f,dict(poster="听琴弦"))
        self.assertNotIn("poster",base)
        self.assertIn("poster",audit["restored"])
        self.assertEqual(f,f2)
        out=arrange(f)
        self.assertIn("社员",out["poster"])
        self.assertIn("示范",out["poster"])
        self.assertIn("不得触碰琴轴",out["summary"])
