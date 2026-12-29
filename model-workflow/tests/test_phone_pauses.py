"""An orphan fix may only add reversible soft line breaks."""
from unittest import TestCase

from model import layout, mobile, publication, word


def entry(text,kind="paragraph",label="",pos=4):
    return dict(type=kind,label=label,
                runs=[dict(text=text[:pos],bold=False),dict(text=text[pos:],bold=True)])


class PhonePauses(TestCase):
    def assert_break(self,row,wanted):
        before=publication.plain(row)
        result=word.phone_runs(row)
        self.assertEqual("".join(r["text"] for r in result),wanted)
        self.assertEqual([dict(r,text=r["text"].replace("\n","")) for r in result],row["runs"])
        self.assertEqual(before,publication.plain(row))

    def test_first_subject_hides_only_an_exact_visible_title(self):
        name="电台社·听我说"
        header="活动预告｜"+name
        subject=dict(entry(name),reading="subject")
        items=[dict(type="image",asset="hero"),dict(entry("试排。"),reading="notice"),subject]
        self.assertTrue(mobile.repeats_masthead(header,items,2))
        self.assertTrue(mobile.repeats_masthead(name,[subject],0))
        for title in ("预告｜听我说","改期｜"+name,"报名提醒｜"+name,header+"第二场"):
            self.assertFalse(mobile.repeats_masthead(title,items,2))
        self.assertFalse(mobile.repeats_masthead(header,[entry("来听一段。"),subject],1))
        self.assertFalse(mobile.repeats_masthead(header,[dict(subject,reading="lead")],0))

    def test_address_is_a_building_and_room(self):
        for place in ("青禾大学\n学生活动中心 206 室","南津校区\n文科楼 A103 教室",
                      "人文交流中心 \n201 会议室","求知学院\n南教学楼 B201 室"):
            text=place.replace("\n","")
            self.assertEqual(layout.room_parts(text),tuple(place.split("\n")))
            self.assert_break(entry(text,"fact","地点"),place)
            self.assertIn("m-unit",mobile.inline(dict(type="fact",label="地点",runs=[dict(text=text,bold=False)])))
        for value in ("中心校区 17","美术学院南楼 206 至 210 室","图书馆旁边集合，雨天改去学校 203 室","美术组工作室"):
            self.assertFalse(layout.room_parts(value))
        r="2031 年 4 月 16 日\n至 4 月 22 日"
        self.assert_break(entry(r.replace("\n",""),"fact","时间"),r)

    def test_signup_keeps_channel_action_and_admission(self):
        for line in ("在社团主页\n填写本场报名表，\n凭确认邮件入场。","在活动网站报名，\n不接受他人代约。",
                     "通过校园平台\n上传作品与授权书。","不用提前预约，\n凭校园卡入馆。"):
            row=entry(line.replace("\n",""),"fact","报名")
            self.assert_break(row,line)
            self.assertEqual(mobile.short_passage(row)["runs"],word.phone_runs(row))
        for protected in ("请在群内联系助教@mail.org。","到“明堂书屋，海报部”主页报名，凭邮件入场。",
                          "外链 https://example.org/signup/choose?field=报名", "在平台预约，\n凭确认邮件入场。"):
            row=entry(protected,"fact","报名")
            self.assertEqual(word.phone_runs(row),row["runs"])

    def test_phrases_preserve_the_action_and_its_actor(self):
        for value in ("队员在操场中央\n试飞两架纸滑翔机。","志愿者们在剧院门口\n收集同学们写的短评。",
                      "刚下课，三位同学\n轮流介绍自己的画。",
                      "大家在看台上\n把落地的位置标到图上。",
                      "只拍桌子和椅子，\n参与人员不入镜。"):
            row=entry(value.replace("\n",""))
            self.assert_break(row,value)
        fits=entry("只拍桌子和椅子，其他人不入镜。")
        self.assertEqual(word.phone_runs(fits),fits["runs"])
        for pair in ("要不要","能不能","需不需要","可不可以"):
            text="直到晚会结束，大家也没有决定"+pair+"进教室。"
            runs=word.phone_runs(entry(text))
            self.assertIn(pair,"".join(r["text"] for r in runs))
        for protected in ("教室里贴了“大家要不要试一试”的标语。","志愿者负责扫码@全体同学。","请读《大家都在图书馆里寻找答案》。"):
            self.assertEqual(layout.phrase_pause(protected),protected)
        row=entry("现场观众预约｜两场戏剧的第一张票")
        row["reading"]="subject"
        self.assert_break(row,"现场观众预约｜\n两场戏剧的第一张票")
