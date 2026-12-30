"""Unfamiliar small examples. No archive, credentials or model required."""
from unittest import TestCase
from unittest.mock import patch
from model import (center, club_editor as club, copy_cards, guided_draft,
                   participation, scene_art, claim_check)
from training.writing import intake_eval


def case(detail="",**overrides):
    event=dict(mode="预告",name="周末交流",date="2032年6月8日",account="校友会",place="东门",
               detail=detail,signup="填写报名表")
    return {**event,**overrides}


DUAL=("活动名称：校园花市\n活动时间：2032年6月8日\n地点：西区长廊\n活动内容：\n"
      "参与者入场签到后领取花卡。\n（二）另行招募志愿者\n值守岗位 9:00-10:00 需3名\n"
      "报名时间：5月2日至5月3日\n报名方式：填写志愿者报名表。\n"
      "录取原则：同岗位满额时随机抽签。\n九、注意事项\n参与者可在校内平台进行活动报名。")


class SourceSafety(TestCase):
    def test_staff_never_inherits_visitor_place_or_registration(self):
        with patch.object(center,"ask",side_effect=AssertionError()):
            out=center.extract(DUAL,True,with_proof=True)
            separate=center.extract(DUAL,True,with_proof=True,role="staff")
        self.assertEqual(out["proof"]["roles"]["selected"],"visitor")
        # The title lookup can fail or find an unrelated cover span.
        unlabelled=center.extract(DUAL.partition("\n")[2],False,with_proof=True)
        self.assertEqual(unlabelled["proof"]["roles"]["line"],5)
        self.assertEqual(separate["proof"]["roles"],dict(line=6,end=10,selected="staff"))
        self.assertNotIn("志愿者",out["detail"])
        self.assertEqual(separate["signup"],"填写志愿者报名表。")
        self.assertEqual(separate["name"],"校园花市｜志愿者招募")
        self.assertFalse(separate["place"] or separate["date"] or separate["deadline"])
        self.assertNotIn("校内平台",str(separate))
        self.assertIn("随机抽签",separate["detail"])
        packet=club.public(case(**separate))
        self.assertIn("3名","".join(s for c in copy_cards.build(packet) for s in c.lines))

    def test_mixed_or_private_crew_paths_fail_closed(self):
        for row in ("报名方式：联系负责人。","报名方式：加入群号 123456789。",
                    "报名方式：填写问卷。\n报名方式：线下登记。","志愿者分工：值班"):
            raw=DUAL.replace("报名方式：填写志愿者报名表。",row)
            with self.assertRaises(ValueError):
                center.extract(raw,True,role="staff")
        with self.assertRaises(ValueError):
            center.extract("招募志愿者",False,role="invalid")

    def test_ambiguity_and_absent_attachments(self):
        source="活动名称：周末交流\n主办单位：青山书院团委\n青山书院学生会\n活动地点：北城市区\n活动内容：详见附件1。"
        with patch.object(center,"ask",side_effect=AssertionError()):
            f=center.extract(source,True,with_proof=True)
        self.assertFalse(f["place"] or f["detail"] or f["account"])
        self.assertTrue({"place","account","detail"}<={q["field"] for q in f["proof"]["questions"]})
        self.assertNotIn("多组时间","".join(f["checks"]))
        self.assertEqual(center.extract("地点：北城广场\n活动内容：见附表后到东门集合。",False)["place"],"北城广场")

    def test_anthology_and_assignments(self):
        intro="校园春季策划\n一、活动内容\n"
        rows=["1、春季诗文征集（5月），负责单位：校团委。请写一首小诗。",
              "2、线上知识竞赛（6月），牵头单位：科协。线上提交。",
              "3、书签设计大赛（6月），承办单位：阅读社。线下评选。"]
        source=intro+"\n".join(rows)
        p=center.extract(source,False,with_proof=True)
        self.assertEqual(len(p["proof"]["parts"]),3)
        self.assertFalse(p["detail"])
        self.assertEqual(center.extract(source,False,part=4)["name"],"线上知识竞赛")
        steps="一、活动流程\n1、比赛开幕，负责单位：校团委。\n2、竞赛组织，负责单位：院团委。\n3、比赛结束，负责单位：后勤部。"
        self.assertFalse(center.extract(steps,False,with_proof=True)["proof"].get("parts"))

    def test_missing_field_hints_are_not_facts(self):
        source="校园体验\n活动将于2033年3月10日14:30在青山报告厅举行。\n活动形式：用一分钟介绍自己喜欢的书。"
        f=center.extract(source,False,with_proof=True)
        extracted={r["field"]:intake_eval._span(source.splitlines(),r) for r in f["proof"]["supplements"]}
        self.assertEqual(extracted["date"],"2033年3月10日14:30")
        self.assertEqual(extracted["place"],"青山报告厅")
        self.assertFalse(f["date"] or f["place"])
        self.assertFalse(any("value" in r for r in f["proof"]["supplements"]))

    def test_evaluation_uses_selected_utf16_and_preserves_qualifiers(self):
        rows=["🌤️活动将于3月1日14时举行","地址待定"]
        date="3月1日14时"
        left=len(rows[0].split(date)[0].encode("utf-16-le"))//2
        selection=dict(field="date",line=1,end=1,left=left,right=left+len(date))
        labels={k:dict(state="missing",value="",lines=[]) for k in intake_eval.FIELDS}
        labels.update(date=dict(state="explicit",value=date,lines=[1]),
                      name=dict(state="explicit",value="不是甲",lines=[1]))
        data=dict(place="礼堂",name="甲",proof={"supplements":[selection]})
        counts=intake_eval.evaluate(rows,dict(fields=labels),data)
        self.assertEqual(counts["date"]["hintExact"],1)
        self.assertFalse(counts["date"].get("auto"))
        self.assertTrue(counts["place"]["uncertainFilled"])
        self.assertFalse(counts["name"]["exact"])
        with self.assertRaises(ValueError):
            intake_eval._span(rows,dict(selection,right=203))


class Editing(TestCase):
    def test_ordinary_nouns_are_not_a_quota(self):
        f=case("在旧书里挑选想推荐的书。牛仔布可以剪裁拼贴。")
        for line in ("翻开一本书，先看哪里？","牛仔布上，哪一块想剪开？","哪一处舍不得动？"):
            self.assertFalse(club.check_line(line,"body",f,""),line)
        for line in ("参加者每人领取一本书。","只交一本书。","大家必须自备一块牛仔布。","看完就能带走一本书。"):
            self.assertTrue(club.check_line(line,"body",f,""),line)
        self.assertTrue(claim_check.issue("从一个镜头聊起","镜头拆装课。"))

    def test_withdrawal_survives_private_contact_filter(self):
        fact="若因特殊情况无法参赛，应及时告知活动负责人。"
        self.assertEqual(guided_draft.public_lines(fact),fact)
        self.assertTrue(guided_draft.internal_line(fact,"到场比赛。"))
        self.assertIn(fact,copy_cards.resolve([],copy_cards.build(case(fact)),{}))
        for raw in (fact[:-1]+"王同学。",fact[:-1]+"，电话 138 0000 0000。", "负责人：学生会主席",
                    fact[:-1]+"邮箱 a@example.org。","请李同学，无法到场请告知负责人。"):
            self.assertTrue(guided_draft.internal_line(raw,raw),raw)

    def test_same_reward_and_exact_redemption(self):
        f=case("活动福利\n一张体验券\n可在服务台兑换礼品\n名额仅限10人")
        cards=copy_cards.build(f)
        self.assertIn("一张体验券，可在服务台兑换礼品",cards[0].lines)
        self.assertFalse(participation.promise_issue(cards[0].lines[0],f["detail"]))
        self.assertTrue(participation.promise_issue("一张体验券，可在服务台兑换礼品","一张体验券\n每人一次\n可在服务台兑换礼品"))
        self.assertTrue(participation.promise_issue("一张体验券，可在服务台兑换奖品",f["detail"]))

    def test_recap_preserves_different_populations(self):
        f=case("当晚共有68人参加。经过选拔，9名选手进入决赛。手绘作品在走廊展出。",mode="回顾")
        cards=copy_cards.build(f)
        joined="\n".join(copy_cards.resolve(["@1"],cards,{}))
        self.assertTrue(all(q in joined for q in ("68人参加","9名选手进入决赛")))
        self.assertFalse(copy_cards.intact(joined.replace("9名","68名"),cards))

    def test_reader_queries_are_not_an_official_ruling(self):
        questions=club.queries(case("30分钟内加10分，20分钟内加20分。"))
        self.assertIn("取最高分",questions[0])
        self.assertFalse(club.queries(case("30分钟内加10分，20分钟内加20分，按最高档不叠加。")))
        self.assertTrue(club.queries(case("摊主入场，参加活动的同学+0.2德育分。")))
        self.assertFalse(club.queries(case("摊主入场，志愿者的学分另计。")))

    def test_placement_and_archival_disclaimer(self):
        f=case("将纸船放在水槽上，观察船底。",past_event=True,event_id="demo-boat",confirmed=True,review_mode="draft")
        draft={"poster":"\n".join([f["name"],"水槽里的轻舟",f["date"],f["place"],f["signup"]]),"title":"水槽里的轻舟","summary":"观察纸船的移动。","body":"把纸船轻轻推向水槽中心。\n\n## 船底\n\n观察纸船的移动。"}
        body=guided_draft.arrange(f,draft,campus=True,authored=True)[0]["body"]
        self.assertLess(body.index("把纸船"),body.index(f["date"]))
        body=guided_draft.arrange(f,draft,style="时间在前",campus=True,authored=True)[0]["body"]
        self.assertGreater(body.index("把纸船"),body.index(f["date"]))
        self.assertTrue(club._redundant("往期活动预告。",f))
        self.assertFalse(club._redundant("往期活动预告里有一张路线图。",f))


class Scenes(TestCase):
    def test_events_have_positive_evidence_and_specific_medium(self):
        for detail,key in (
                ("用旧牛仔布改造包。","denim"),("极限飞盘赛中练习传盘。","disc"),
                ("拿到游园手册，前往投壶摊位。","gardenwalk"),("在摊位前以物换物。","market"),
                ("将推荐的书写在便签上。","noteshelf"),("心理体验课设有沙盘创作。","sandstory"),
                ("用旋风装重新装订古籍。","paperleaf"),("演讲选手讲述旅行经历。","speechdesk")):
            self.assertEqual(scene_art.match(case(detail)),key)
        self.assertEqual(scene_art.preferred("denim","预告"),"photo")
        self.assertEqual(scene_art.preferred("denim","回顾"),"illustration")
        self.assertEqual(set(scene_art.choices("disc")),{"photo","anime","illustration"})

    def test_possible_weather_change_does_not_hide_an_actual_change(self):
        base="参赛者进行极限飞盘分组赛。\n3.如遇天气变化，时间将另行通知。"
        self.assertEqual(scene_art.match(case(base)),"disc")
        for note in ("比赛取消。","时间另行通知。","比赛改期。"):
            self.assertFalse(scene_art.match(case(base+"\n"+note)))
        self.assertFalse(scene_art.match(case("本次不进行极限飞盘分组赛。")))
        self.assertFalse(scene_art.match(case("不回收牛仔布，只讨论旧衣改造。")))
