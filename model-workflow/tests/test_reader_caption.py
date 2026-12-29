"""Poster copy should carry its subject, keep locations exact and never promise participation."""
from unittest import TestCase
from model import drafts,editorial,guided_draft,reader_caption


def event(text,**other):
    f=dict(mode="预告",name="试做一本小册子",account="青年书社",detail=text,
           confirmed=True,credits={},demo=True,place="图书馆南楼",date="明年春天",event_id="mock")
    if other.get("mode","预告")=="预告":
        f["signup"]="在社团主页填写表格。"
    return dict(f,**other)


def process(f):
    draft=drafts.normalize(f,dict(body=drafts.local_body(f)),[])
    return guided_draft.arrange(f,draft,material_layout="letter")


class Captions(TestCase):
    def test_change_notice_not_chopped_if_too_long(self):
        s="画板借用地点从一楼改为图书馆南楼。"
        for venue,phrase in (("图书馆南楼","画板借用地点改为图书馆南楼"),("二楼","")):
            f=event(s,mode="通知",place=venue)
            self.assertEqual(reader_caption.source(f,[s],s,False)[0],phrase)
        self.assertEqual(reader_caption.source(dict(f,past_event=True),[s],s,False),("",""))

    def test_select_only_the_public_object_of_choice(self):
        s="参加者可以自己选线的颜色。"
        out,trace=process(event(s+"穿线由老师完成，不能自己操作。"))
        self.assertNotIn("你来穿线",out["poster"])
        self.assertIn("由老师完成",out["body"])
        self.assertEqual(reader_caption.source(event(s),[s],s,False)[0],"可以自己选线的颜色")
        for bad in ("计划"+s, "如果老师来了，"+s, "需先登记。","内部备注："+s, "是否参加由本人决定。"):
            self.assertFalse(reader_caption.source(event(bad),[bad],bad,False)[0])

    def test_two_equal_teams_one_invitation(self):
        s="摄影组负责拍摄，剪辑组负责后期。"
        f=event(s+"填表时只能选一组。",name="校电视台招新")
        out,trace=process(f)
        self.assertEqual(out["poster"].splitlines()[1],"摄影组和剪辑组")
        self.assertIn("并列",trace["reader"]["poster_reason"])
        self.assertIn("只能选一组",out["body"])

    def test_hopeful_recap_does_not_outlive_the_body(self):
        f=event("本场活动圆满结束。社员给短片配了两段不同的音乐。第一遍听弦乐，第二遍听鼓点。",
                name="听音专场",mode="回顾")
        out,_=process(f)
        self.assertNotIn("圆满结束",str(out))
        self.assertIn("配了两段",out["summary"])
        self.assertNotIn("报名",out["poster"])

    def test_keep_beneficiaries_and_optional_ending_after_actions(self):
        self.assertIn("每人为他人贴",editorial.reader_line("每人为他人贴一枚作品标签。"))
        f=event("1. 工作人员于 13:00 到场布置展台。\n2. 参与者自行选择图案，将图案印在布上。\n3. 待布晾干后带走。\n4. 活动结束后合影自愿参加，工作人员清场。")
        out,_=process(f)
        self.assertNotIn("13:00",str(out))
        self.assertIn("自己选图案",out["body"])
        self.assertLess(out["body"].index("带走"),out["body"].index("合影自愿参加"))
        self.assertEqual(out["body"].count("合影自愿参加"),1)
