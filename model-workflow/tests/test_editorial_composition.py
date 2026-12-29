"""Paragraph requests, summary context and safe standalone poster captions."""
from unittest import TestCase
from model import composition, excerpts, reader_copy
from training.writing.run import requests_for
if __package__:
    from .test_editorial_limits import make
else:
    from test_editorial_limits import make


def cap(s,mode="预告",verbatim=False):
    return excerpts.caption(dict(mode=mode,detail=s,name="周五讲堂"),[s],verbatim=verbatim)[0]


class CopyDesk(TestCase):
    def test_parallel_roles_and_objects(self):
        line="一组在窗边抖动报纸，另一组往铁盘里倒黄豆。"
        self.assertEqual(cap(line),"一组抖动报纸，一组倒黄豆")
        self.assertFalse(cap(line,verbatim=True))
        self.assertFalse(cap("一组在门口抖动报纸，另一组在窗边抖动报纸。"))
        self.assertFalse(cap("一组在室内画画，另一组在室外画画。"))
        self.assertFalse(cap("一组在湖边写字，另一组可在教室里写字。"))
        self.assertEqual(cap("教练把两把穿线磅数不同的球拍放在桌上，分别敲一敲拍面。"),"教练敲一敲拍面")
        self.assertFalse(cap("教练把两把穿线磅数不同的球拍放在桌上，分别敲一敲拍面。",verbatim=True))
        self.assertEqual(cap("同学们把二十盘旧磁带按年份排成两列。","回顾"),"二十盘旧磁带按年份排成两列")

    def test_never_cut_at_a_condition_or_reference(self):
        for s in ("同学们拍摄晚霞，但仅限拿到许可的人。","只有社员获准，同学们才可拍摄晚霞。",
                  "建议同学们在离场前拍下作品。","若云层散开，同学们拍摄晚霞。",
                  "同学们拍摄晚霞，万一有雨改期。","当日假如能开馆，同学们拍摄晚霞。",
                  "同学们拍摄晚霞，申请尚未获批。","同学们拍摄晚霞，需要社团同意。",
                  "你可以把它放进信封。","大家先将它们放进水里。","其中一枚印在书签上。",
                  "未取得同意的照片不可以展示。","再把它贴在书的背面。","请勿拍摄场馆内的展品。"):
            with self.subTest(source=s):
                self.assertFalse(cap(s))

    def test_requests_preserve_every_character(self):
        rows=["纸船在水面上走了一小段。","能走多远？","大家用粉笔在岸上做了记号。",
              "一共有十艘船到达了桥下。","其中两艘船还需要修理。"]
        for text,t in [("正文两三段。",(2,3)),("控制在2到4个自然段",(2,3,4)),("分为三段即可",(3,)),
                       ("保持原有分段",()),("不想控制在两段。",()),("每段两句话。",()),("开头两段，带上标题。",())]:
            self.assertEqual(composition.target(text),t,text)
        for n in (2,3):
            out=composition.paragraphs(rows,(n,))
            self.assertEqual(len(out),n)
            self.assertEqual("".join(out),"".join(rows))
            self.assertIn("能走多远？大家用粉笔","\n".join(out))
            self.assertIn("桥下。其中两艘","\n".join(out))
        for blocked in (["## 旧标题",*rows],["1. 原话。",*rows],["好"*90+"。",*rows]):
            self.assertEqual(composition.paragraphs(blocked,(2,)),blocked)

    def test_no_order_change_for_a_tentative_claim_or_user_veto(self):
        rows=["同学们在楼前摆好长桌。","最终装好的灯有三盏。","其中一盏还需要换灯泡。"]
        def order(group,style,allow=True):
            return composition.preference(dict(detail="".join(group),mode="回顾"),group,style,can_move=allow)[0]
        self.assertEqual(order(rows,"先写成品。"),["装好的灯有三盏。",rows[2],rows[0]])
        self.assertEqual(order(rows,"先写成品。",False),rows)
        for style in ("不要从成品说起。","先写成品，按原句顺序。","保持顺序。"):
            self.assertEqual(order(rows,style),rows)
        for item in ("希望装好的灯有三盏。","据传装好的灯有三盏。","最终装好的灯可能有三盏。"):
            group=[rows[0],item]
            self.assertEqual(order(group,"从成品说起。"),group)

    def test_activity_role_and_scope(self):
        jobs=requests_for("campus")
        self.assertEqual(reader_copy.role(jobs["c07"]["facts"]),"观演")
        self.assertEqual(reader_copy.role(jobs["c05"]["facts"]),"征集")
        for i,key in [("c05","听到的一段声音"),("c05","本人明确同意"),("c09","标出你最常去的三处地方"),
                      ("c10","高年级同学回答"),("c10","请勿在纸条上写学号"),("c04","小物件"),("c15","地点尚未确认")]:
            summary=make(jobs[i])[0]["summary"]
            self.assertIn(key,summary)
            self.assertLessEqual(len(summary),60)
        src="大家在纸上写下出发时间。原定计划取消。请勿在纸条上写学号。"
        note=src.split("。")[-2]+"。"
        self.assertEqual(excerpts.contextual_summary(note,src,src,[src]),note)
        self.assertEqual(make(jobs["c14"])[0]["summary"],"装好的小凳子有三把，其中一把还需要修整。")
        self.assertIn("2 个正文段落",make(jobs["c15"])[1]["reader"]["advice"])
