"""A wrong scene is harder to catch than a generic illustration."""
import base64
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from model import center, excerpts, guided_proof, painting, poster, scene_art, showcase, studio, visual


FLY="队员在田径场试飞两架纸滑翔机。大家在看台上把每次落地的位置标到图上。只有队员能进场捡飞机。遇雨改看试飞录像。"
ROOM="用瓦楞纸拼一间宿舍，桌椅用杂志做。"
SKATE="请带上轮滑鞋到场练习。"
SPORT="听众坐在场边看台上。大家轮流解说，下起雨后回到室内场馆。"


def event(detail=FLY,**fields):
    f=dict(mode="预告",account="青禾社团",name="操场开放日",date="2030 年 4 月 5 日 15:00",
           place="南田径场",signup="提交报名表并收到确认邮件后方可入场。",detail=detail,demo=True,confirmed=True)
    return dict(f,**fields)


class Stock(TestCase):
    def test_demonstration_needs_positive_evidence_and_a_safe_image(self):
        base="桌上有纸桥，纸张折成了几道棱。"
        action="现场由老师往桥上逐枚加垫圈。"
        ban="观众不能碰桥，也不能上台加垫圈。"
        self.assertEqual(scene_art.match(event(base+action+ban)),"bridgepaper")
        self.assertEqual(scene_art.match(event(base+"社员会亲自加垫圈。"+ban)),"bridgepaper")
        for s in (base+ban,base+"老师不会加垫圈。"+ban,base+action+"老师不能上台加垫圈。",
                  base+"老师会加垫圈的视频。"+ban,base+"学生上台加垫圈。"+ban,
                  base+"现场的观众不可上台加垫圈。",base+action+"老师不可上台加垫圈。",
                  base+"同学们看一遍。"*5+action+ban,base+"\n内部安排\n"+action):
            self.assertNotEqual(scene_art.match(event(s)),"bridgepaper",s)
        self.assertEqual(scene_art.match(event("调好话筒和耳机，试着念出一段旧报纸。")),"broadcast")
        for s in ("借话筒和耳机。","上次在录音室试读了两遍。戴着耳机听。","内部安排\n戴着耳机对着麦克风念稿。",
                  "同学们戴上耳机，试着对话筒读稿。全程不开麦。","并不使用耳机，直接对着话筒读稿。"):
            self.assertFalse(scene_art.match(event(s)),s)

    def test_material_beats_title_and_internal_arrangements(self):
        self.assertFalse(scene_art.ERRORS)
        for s,title in ((ROOM,"miniature"),("学生用硬纸壳搭建寝室模型。","miniature"),
                        (SKATE,"skates"),(FLY,"glider"),("先在操场集合。我们会放飞纸飞机。","glider")):
            f=event(s,name="社团体验")
            self.assertEqual(scene_art.match(f),title)
            self.assertEqual(center.illustration(f)["key"],title)
            self.assertEqual(scene_art.SCENES[title]["label"],visual.STOCK[title])
            self.assertFalse(scene_art.match(dict(f,mode="通知")))
        report="上半场由三位同学坐在看台上解说。下半场因雨停赛。"
        self.assertEqual(scene_art.match(event(report,mode="回顾")),"commentary")
        self.assertFalse(scene_art.match(event(report)))
        self.assertFalse(scene_art.match(event(SPORT,mode="回顾")))
        self.assertFalse(scene_art.match(event(report.replace("因雨","没有因雨"),mode="回顾")))
        for s in ("","只做理论介绍。","搭档从寝室带纸板。","来宿舍楼下做纸板灯。",
                  "寝室模型放在展柜中。大家用纸板制作一张明信片。",
                  "教学楼里展示纸飞机。队员在操场试飞无人机。","室内体验直排轮。",
                  "只看训练录像，大家不用穿轮滑鞋。","轮滑鞋体验课推迟至下周。",
                  "不安排试飞纸滑翔机。操场只集合。","队员在操场试飞了一架纸飞机。",
                  "因天气原因，原计划在操场试飞纸滑翔机，现改成参观。",
                  "上学期在操场试飞两架纸滑翔机。今天在教室看视频。",
                  "工作人员在操场试飞纸滑翔机，负责物料。","同学到场签字。\n内部备注："+FLY,
                  SKATE+ROOM,FLY+"活动已取消。","听完再讨论。\n负责物料：轮滑鞋训练。",
                  "在操场不放飞纸飞机。","改为线上分享。"+FLY,
                  "在操场集合。"+"讲解注意事项。"*5+"队员试飞纸飞机。"):
            with self.subTest(s=s):
                f=event(s,name="纸飞机试飞日",account="青禾轮滑社")
                self.assertFalse(scene_art.match(f))
                self.assertFalse(center.illustration(f)["key"])
        for item in (None,[],{},{"mode":"撤回"},{"mode":"回顾","name":[]},{"mode":"预告","detail":"长"*100001}):
            with self.assertRaises(ValueError):
                center.illustration(item)

    def test_brief_is_independent_of_private_details(self):
        f=event(FLY+"\n内部备注：小周收尾，费用另记。",name="拱桥旁的活动")
        preview=center.illustration(f)
        self.assertEqual(preview["key"],"glider")
        text=painting.prompt(f,"蓝色铅笔")
        self.assertIn("滑翔机",text)
        self.assertIn("蓝色铅笔",text)
        for item in ("拱桥","青禾","上周","小周","确认邮件","费用","2030"):
            self.assertNotIn(item,text+json.dumps(preview,ensure_ascii=False))

    def test_catalog_rejects_bad_coordinates_duplicate_bytes_and_tampering(self):
        with TemporaryDirectory() as folder:
            d=Path(folder)
            data=(scene_art.ROOT/"glider.png").read_bytes()
            (d/"glider.png").write_bytes(data)
            original=deepcopy(scene_art.SCENES["glider"])
            sheet=d/"场景插画.json"
            for change in (dict(id="../secret"),dict(column_x=48),dict(column_x=True),dict(sha256="0"*64),
                           dict(label="<b>一</b>"),dict(require=[["纸"]]),dict(label=""),
                           dict(colors=["red"]*5),dict(together=[0,8]),dict(together=[0,0]),
                           dict(modes=["摘要"]),dict(details=[[1,2],[101,1]]), dict(crop=[1,2])):
                sheet.write_text(json.dumps([dict(original,**change),original,original]))
                items,errors=scene_art.catalog(d)
                self.assertEqual(list(items),["glider"])
                self.assertEqual(len(errors),2)
            sheet.write_text(json.dumps([original]))
            self.assertFalse(scene_art.catalog(d)[1])
            (d/"glider.png").write_bytes(data+b"changed")
            self.assertFalse(scene_art.catalog(d)[0])
            with patch.object(visual,"LIBRARY",d), self.assertRaises(ValueError):
                visual.make(d/"new.png","glider")

    def test_condition_is_fallback_and_staff_keep_their_role(self):
        line="在看台上把每次落点标到图上"
        for src in (FLY,FLY.replace("田径场","操场中央"),FLY.replace("田径场","运动场")):
            for first in ("校园预告",src.split("。")[0],"遇雨改看试飞录像"):
                f=event(src)
                result=dict(poster="\n".join(["活动",first,"时间","地点","报名"]),summary="",body=src)
                self.assertTrue(excerpts.finish(f,result,[src],False))
                self.assertEqual(result["poster"].splitlines()[1],line)
                self.assertIn("只有队员能进场捡飞机。",result["body"])
                self.assertFalse(excerpts.reader_action(f,[src],verbatim=True)[0])
        for src in (FLY.replace("大家","助教"),FLY.replace("大家","部分同学"),"假如天气好，"+FLY,FLY+"有误，已取消。"):
            self.assertFalse(excerpts.reader_action(event(src),[src])[0])
        s="老师在台上朗读短文。观众可以记录听到的韵脚。"
        self.assertEqual(excerpts.reader_action(event(s),[s])[0],"观众可以记录听到的韵脚")
        s="场边画着两条线。第一次来练习的同学只走平路。遇雨改看教学视频。"
        self.assertEqual(excerpts.caption(event(s),[s])[0],"第一次来练习的同学只走平路")

    def test_actual_export_and_photo_reflow(self):
        with TemporaryDirectory() as folder:
            d=Path(folder)
            first=center.create(dict(facts=event(),guided=True,localWriter=False,layout="feature"),store=d)
            origin=d/first["id"]
            self.assertEqual(first["theme"],"glider")
            self.assertEqual(first["guidance"]["actual_layout"],"column")
            self.assertIn("落点",first["copy"]["poster"])
            self.assertIn("遇雨",first["copy"]["body"])
            self.assertIn("折纸滑翔机",first["artPrompt"])
            alt=scene_art.SCENES["glider"]["alt"]
            with ZipFile(origin/"秀米带图稿.docx") as doc:
                self.assertIn(alt,doc.read("word/document.xml").decode())
            plate=origin/"海报与封面"
            self.assertFalse(guided_proof.centered_cover_check(plate))
            self.assertEqual((plate/"秀米居中裁切封面.svg").read_text(encoding="utf8").count("<use "),2)
            self.assertIn('id="tagline"',(plate/"海报.svg").read_text(encoding="utf8"))
            previous=(origin/"素材/主视觉.png").read_bytes()
            self.assertEqual(previous,(scene_art.ROOT/"glider.png").read_bytes())
            other=base64.b64encode((scene_art.ROOT/"garden.png").read_bytes()).decode()
            revised=center.reflow(dict(id=first["id"],theme="keep",image=other),store=d)
            output=d/revised["id"]
            self.assertNotEqual(revised["id"],first["id"])
            self.assertFalse(revised.get("artSource"))
            self.assertFalse(studio.read(output/"审核.json")["errors"])
            self.assertFalse(guided_proof.centered_cover_check(output/"海报与封面"))
            self.assertEqual((origin/"素材/主视觉.png").read_bytes(),previous)
            self.assertNotIn(alt,(output/"版式.json").read_text(encoding="utf8"))
            self.assertNotIn("composition-column",(output/"海报与封面/海报.svg").read_text(encoding="utf8"))
            actual=poster.load_art(output/"素材/主视觉.png")
            self.assertIsNone(scene_art.identify(actual))
            self.assertNotIn("<use ",poster.center_art(actual,656))

            page=showcase.build([("两次</script>校对",output,origin)],"配套试读.html")
            self.assertNotIn("两次</script>",page)
            for s in (str(d),first["id"],first["artPrompt"],FLY,"project.json","facts_hash"):
                self.assertNotIn(s,page)
            self.assertIn("在看台上把每次落点标到图上",page)
            with self.assertRaises(ValueError):
                showcase.build([("错误链接",origin,None)],"../越界.html")
            changed=studio.read(output/"project.json")
            changed["facts"]["place"]="改到另外一处"
            (output/"project.json").write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError,"资料已变化"):
                showcase.build([("不同内容",output,origin)])
            # Single editions are also used with exports stripped of project.json.
            with patch.object(showcase,"_picture",return_value="data:image/png;base64,AA=="):
                self.assertNotIn("改到另外一处",showcase.build([("单稿",output,None)]))
                audit=studio.read(output/"审核.json")
                audit["facts_hash"]=studio.checksum(changed["facts"])
                (output/"审核.json").write_text(json.dumps(audit))
                with self.assertRaisesRegex(ValueError,"同一份活动资料"):
                    showcase.build([("不同活动",output,origin)])
