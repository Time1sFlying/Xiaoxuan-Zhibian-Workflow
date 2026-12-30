"""Structured, incomplete, and flattened plans must remain auditable."""
from unittest import TestCase
from unittest.mock import patch
import json
from model import center, club_editor, club_voice, voice, notice


def intake(text):
    return center.extract(text,False,with_proof=True)


def span(text,ref):
    rows=text.splitlines()
    value="\n".join(rows[ref["line"]-1:ref["end"]])
    if "left" in ref:
        value=value.encode("utf-16-le")[2*ref["left"]:2*ref["right"]].decode("utf-16-le")
    return value


class Incoming(TestCase):
    def test_multiline_cover_with_institution(self):
        sample="青 山 大 学\n松风书院\n“重读一本书”\n旧书交换活动\n策\n划\n书\n一、活动时间：2030年5月1日\n二、活动地点：南门广场\n主办方：松风书院\n活动内容：给书写上推荐语。"
        out=intake(sample)
        self.assertEqual(out["name"],"“重读一本书”旧书交换活动")
        ref=next(x for x in out["proof"]["locations"] if x["field"]=="name")
        self.assertIn("重读",span(sample,ref))
        self.assertTrue(ref["used"])
        self.assertEqual(intake(sample+"\n活动名称：书的漂流")["name"],"书的漂流")
        for value in ("志愿服务中心","暑假活动（待定）","学生会","“书”初稿","内部讨论活动"):
            self.assertFalse(intake(sample.replace("“重读一本书”\n旧书交换活动",value))["name"],value)

    def test_schedule_and_hall_on_same_line(self):
        raw="活动时间：2030年10月31日9:30-11:30活动地点：景明楼201室"
        f=intake(raw)
        self.assertEqual(f["date"],"2030年10月31日9:30-11:30")
        self.assertEqual(f["place"],"景明楼201室")
        for found in f["proof"]["locations"]:
            self.assertEqual(span(raw,found),f[found["field"]])
        pending=intake(raw.replace("景明楼201室","暂定景明楼"))
        self.assertFalse(pending["date"] or pending["place"])
        self.assertEqual(pending["proof"]["questions"][0]["field"],"date")

    def test_venue_in_intro_can_only_challenge(self):
        intro="为了让大家交流，读书活动将于2031年6月9日晚在城东图书馆报告厅举行。"
        self.assertFalse(intake(intro)["place"])
        f=intake(intro+"\n活动地点：文科楼A205")
        self.assertFalse(f["place"])
        self.assertEqual(sum(x["conflict"] for x in f["proof"]["locations"]),2)
        self.assertEqual(intake("去年，"+intro+"\n地点：文科楼A205")["place"],"文科楼A205")
        self.assertEqual(intake(intro+"\n地点：图书馆报告厅")["place"],"图书馆报告厅")

    def test_flattened_table_public_columns(self):
        raw=("三、活动安排\n时间\n具体流程\n负责人\n[姓名已省略]\n活 动 前 期\n10月1日\n清点器材\n"
             "活 动 流 程\n10月4日\n工作人员到场布置场地。\n同学可到图书馆二楼领取书签。\n"
             "把自己的推荐语写到书签上。\n活 动 后 期\n工作人员清点器材。")
        f=intake(raw)
        self.assertIn("同学可到",f["detail"])
        self.assertIn("推荐语",f["detail"])
        self.assertNotIn("清点",f["detail"])
        self.assertNotIn("工作人员",f["detail"])
        self.assertNotIn("姓名",json.dumps(f,ensure_ascii=False))
        self.assertFalse(f["date"])

    def test_notice_lead_distinguishes_name_and_host(self):
        raw=("🌲大家好，美术学院手工社将举办彩绘帆布袋体验活动。现将安排通知如下。\n"
             "活动时间：2031年5月3日\n地点：艺体楼101室\n报名方式\n请扫描下方二维码填写报名表。\n活动内容：给帆布袋画花。")
        f=intake(raw)
        self.assertEqual(f["name"],"彩绘帆布袋体验活动")
        self.assertEqual(f["signup"],"请扫描下方二维码填写报名表。")
        self.assertFalse(f["account"])
        self.assertEqual([span(raw,c) for c in f["proof"]["supplements"] if c["field"]=="account"],["美术学院手工社"])
        self.assertFalse(intake(raw.replace("将举办","去年举办"))["name"])
        self.assertFalse(intake("报名方式：点击报名。[链接已省略]")["signup"])
        self.assertFalse(intake("报名方式\n请填写真实姓名。")["signup"])

    def test_different_audiences_do_not_share_an_application(self):
        detail=("参与者入场签到后领取一本手册。\n（二）另行招募志愿者\n报名时间：5月2日至5月3日\n"
                "报名方式：填写志愿者报名表。\n九、注意事项\n参与者可在校内平台进行活动报名。\n请在湖边注意安全。")
        raw="活动名称：游园会\n活动内容：\n"+detail
        with patch.object(center,"ask",side_effect=AssertionError()):
            f=center.extract(raw,True,with_proof=True)
        self.assertFalse(f["deadline"] or f["signup"])
        self.assertNotIn("志愿者",f["detail"])
        proposed=[r for r in f["proof"]["supplements"] if r["field"]=="signup"]
        self.assertEqual(span(raw,proposed[0]),"参与者可在校内平台进行活动报名。")
        material=dict(mode="预告",name="游园会",detail=detail)
        out=club_editor.public(material)
        self.assertIn("注意安全",out["detail"])
        self.assertNotIn("志愿者",out["detail"])
        self.assertNotIn("5月2日",out["detail"])
        self.assertEqual(club_editor.genre(out),"游园与市集")
        with self.assertRaisesRegex(ValueError,"志愿者"):
            club_editor.public(dict(material,signup="填写志愿者报名表。"))
        self.assertEqual(club_editor.public_scope(dict(material,name="游园会志愿者招募"))[1],False)

    def test_series_vs_a_single_contest(self):
        text=("校园艺术节活动方案\n一、活动安排\n（一）纸艺设计大赛\n时间：2031年3月21日\n地点：一号报告厅\n"
              "（二）风景摄影比赛\n时间：2031年4月9日\n地点：二号报告厅\n五、总体要求\n经费预算：略")
        f=intake(text)
        self.assertEqual(len(f["proof"]["parts"]),2)
        self.assertFalse(f["name"] or f["date"] or f["place"])
        p=center.extract(text,False,with_proof=True,part=6)
        self.assertEqual((p["name"],p["date"],p["place"]),("风景摄影比赛","2031年4月9日","二号报告厅"))
        routine="读书节活动方案\n（一）活动地点\n图书馆一楼\n（二）活动对象\n全体同学\n（三）比赛安排\n初赛、决赛"
        self.assertNotIn("parts",intake(routine)["proof"])

    def test_clear_material_is_not_a_staff_task(self):
        intro="活动简介：同学们可以试着折出自己喜欢的纸船，随后制作船帆。\n活动流程：\n工作人员提前到场。\n各部门负责场地布置。"
        proof=intake(intro)
        self.assertIn("纸船",proof["detail"])
        self.assertNotIn("各部门",proof["detail"])


class AccountVoice(TestCase):
    def test_style_file_is_validated_and_topic_limited(self):
        catalog=club_voice._catalog()
        self.assertGreaterEqual(len(catalog),10)
        for row in catalog.values():
            voice.validate(row["card"],row["card"]["mode"])
        auto=club_voice.select({"name":"秋季征稿","mode":"预告"},"")
        self.assertEqual(auto["family"],"院刊征稿")
        self.assertIn("读者视角",auto["features"])
        self.assertFalse(club_voice.select({"name":"秋季征稿","mode":"通知"},""))
        self.assertFalse(club_voice.select({"name":"话剧演出","mode":"预告"},"不参考旧稿"))
        self.assertFalse(club_voice.select({"name":"春天","mode":"预告"},""))

    def test_selected_voices_and_writing_preferences_win(self):
        card=club_voice._catalog()["collect"]["card"]
        f=dict(mode="预告",name="音乐会")
        got=club_voice.select(f,"仅用陈述句，不使用第二人称，段落连写",card=card)
        self.assertEqual(got["source"],"selected")
        self.assertFalse(got.get("features"))
        self.assertNotIn("直接对读者说","".join(got["tips"]))
        self.assertEqual(club_voice.select(f,"",existing=dict(matches=1)),dict(matches=1))

    def test_ignore_html_sidebar_not_a_real_opening(self):
        examples=["# 书画社春季回顾\n目录\n2025 年 3 月 4 日，书画社在画室重聚。\n屏风上放着同学们新画的山茶花。\n老社员示范了怎样用干笔画出花蕊。",
                  "# 摄影课回顾\n目录\n2023　年 5　月 7 日，我们拍了校园里刚开出的紫藤。\n暮色里每个人拍到的颜色都不一样。\n树下的人仰起头在找光。",
                  "# 棋社记事\n正文\n2022年 10 月 2 日，围棋赛举行。\n参赛同学从各个校区赶来。\n复盘时，老师把对弈双方的关键落子重新摆到棋盘上。"]
        stats,_=voice.learn(examples,"回顾")
        for key in ("首句点明时间","开头出现时间"):
            self.assertEqual(stats["hits"][key],3)
