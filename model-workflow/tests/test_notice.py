"""Resilient intake for pasted announcements. The caller must still confirm every field."""
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from docx import Document

from model import center, editorial, materials


def extract(text):
    return center.extract(text,False,with_proof=True)


class Notice(TestCase):
    def test_two_languages_no_inferred_signup(self):
        a="本页更新于 2026年12月1日\n晚宴时间 / Time\n\n4月4日（周六）18:30—20:30\n晚宴地点 Venue\n西区报告厅\n报名方式 / Registration\n名额有限，先到先得。"
        r=extract(a)
        self.assertEqual(r["place"],"西区报告厅")
        self.assertEqual(r["date"],"4月4日（周六）18:30—20:30")
        self.assertFalse(r["signup"])
        self.assertFalse(r["deadline"])
        self.assertTrue(any("年份" in s for s in r["checks"]))
        self.assertTrue(any("二维码" in s for s in r["checks"]))
        self.assertEqual([(s["line"],s["end"]) for s in r["proof"]["locations"]],[(2,4),(5,6)])
        self.assertNotIn("西区",json.dumps(r["proof"],ensure_ascii=False))
        self.assertNotIn("proof",center.extract(a,False))

    def test_multiline_chinese_headers_and_place_specifics(self):
        x=extract("主办单位\n学校美术协会\n活动名称：\n木版画展\n日期：Time\n2020年10月2日，14:30\n地点 / Location\n图书馆一楼\n（14:15在西门集合）\n报名截止日期：9月25日\n对象：本科生")
        self.assertEqual(x["name"],"木版画展")
        self.assertEqual(x["place"],"图书馆一楼（14:15在西门集合）")
        self.assertEqual(x["account"],"学校美术协会")
        self.assertEqual(x["audience"],"本科生")
        self.assertEqual(x["deadline"],"9月25日")
        self.assertTrue(editorial.is_past(dict(mode="预告",date=x["date"]),date(2024,8,8)))
        self.assertTrue(any("日期已过" in s for s in x["checks"]))

    def test_combined_heading_is_not_the_first_stop_of_an_itinerary(self):
        simple="时间 & 地点 Time & Venue\n2024年3月14日 15:00\n书院多功能厅"
        for heading in ["日期与地点","时间 / 地点","活动时间和地点","时间及地点 Time & Location"]:
            r=extract(simple.replace("时间 & 地点 Time & Venue",heading))
            self.assertEqual(r["date"],"2024年3月14日 15:00")
            self.assertEqual(r["place"],"书院多功能厅")
        for text in [simple+"\n2024年4月1日 10:00\n西湖活动中心",
                     "时间和地点\n甲书院\n5月6日 15:00\n厨房\n乙书院\n5月9日 15:00\n厨房",
                     "时间\n5月6日 15:00\n5月7日 15:00\n地点\n东区工作室\n西区工作室"]:
            self.assertFalse(extract(text)["date"])
            self.assertFalse(extract(text)["place"])
        self.assertFalse(extract("上课时间\n5月8日、5月10日 17:00\n5月12日、5月20日 19:00")["date"])

    def test_adjacency_is_required_for_pairs(self):
        s="时间：周一下午\n地点：艺术楼\n时间 / Time\n3月2日\n地点：西门"
        r=extract(s)
        self.assertFalse(r["date"] or r["place"])
        self.assertTrue(any("时间、地点" in t for t in r["checks"]))
        self.assertEqual(len(r["proof"]["pairs"]),2)
        self.assertTrue(all(p["conflict"] for p in r["proof"]["locations"]))
        for bad in [s.replace("周一下午","周一下午\n另一场"),s+"\n时间：周一下午",
                    "时间：周一\n时间：周二\n地点：杭州\n地点：宁波",s+"\n地点：西门"]:
            self.assertEqual(extract(bad)["proof"]["pairs"],[],bad)

    def test_label_heading_alone_never_becomes_a_value(self):
        for text in ["时间：Time\n地点：Location","时间 / Time\n名额有限\n地点 Venue\n请关注通知",
                     "时间\n报名截止：5月3日\n地点\n报名方式：请在群公告填写表单",
                     "快来看看！\n第12期讲座将于3月15日在科技馆举行。",
                     "3月1日起开放预约\n时间\n待确认\n地点\n内部讨论室\n报名方式\n待定",
                     "年会时间\n2024年10月10日\n海报地点\n观众席"]:
            r=extract(text)
            self.assertFalse(r["date"] or r["place"],text)
        self.assertEqual(extract("时间：今天\n时间 / Time\n4月21日")["date"],"")
        self.assertFalse(extract("地点\n快来参加书院活动！")["place"])

    def test_ai_cannot_override_source_or_arbitrate(self):
        with patch.object(center,"ask",return_value=dict(date="2040年8月31日",place="异地分会场",signup="在线支付")):
            out=center.extract("时间\n8月31日\n地点\n教学楼\n报名方式 / Registration",True)
            self.assertEqual((out["date"],out["place"],out["signup"]),("8月31日","教学楼",""))
            alt=center.extract("时间：今天\n时间：明天\n下一场另行通知",True)
            self.assertFalse(alt["date"] or alt["place"])

    def test_intake_four_cell_table_and_utf16_offsets(self):
        with TemporaryDirectory() as td:
            doc=Document()
            table=doc.add_table(rows=1,cols=4)
            for el,text in zip(table.rows[0].cells,("活动时间","12月31日","活动地点","礼堂")):
                el.text=text
            file=Path(td)/"in.docx"
            doc.save(file)
            out=materials.intake([file])
            self.assertEqual(out["facts"]["place"],"礼堂")
            self.assertEqual(out["facts"]["date"],"12月31日")
        line="活动名称：一盏灯🏮和一封信"
        point=extract(line)["proof"]["locations"][0]
        raw=line.encode("utf-16-le")
        self.assertEqual(raw[point['left']*2:point['right']*2].decode("utf-16-le"),"一盏灯🏮和一封信")
