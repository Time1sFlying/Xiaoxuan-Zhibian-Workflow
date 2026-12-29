"""The optional public archive reader must never follow a WeChat redirect."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from model import club_index as ci

LINK = "https://mp.weixin.qq.com/s/example-link-12345678"


def page(*ids, key="172452"):
    listing = "".join(
        f'<a href="redir.php?catalog_id={key}&amp;object_id={i}">'
        '<p class="d">7</p><p class="y">2025-02</p>'
        '<p class="title">纳新 &lt;俱乐部&gt;</p><p>这是目录摘要，不是标题。</p></a>'
        for i in ids
    )
    return ('<meta charset="gb2312"><title>社团风采</title>'+listing).encode("gb18030")


class Directory(TestCase):
    def test_content_and_redirect_are_separate(self):
        link=ci.listing(page("998"))[0]
        self.assertEqual(link["date"],"2025-02-07")
        self.assertEqual(link["title"],"纳新 <俱乐部>")
        self.assertRaises(ValueError,ci.listing,b"<title>login</title>")
        self.assertRaises(ValueError,ci.listing,page("998",key="54"))
        partial=ci.record(link,302,location=LINK+LINK)
        self.assertEqual(partial["wechat"],LINK)
        self.assertIn("重复两遍",partial["note"])
        self.assertEqual(partial["blocks"],[])
        self.assertEqual(ci.record(link,302,location=LINK+"?token=do-not-keep")["wechat"],LINK)
        self.assertFalse(ci.record(link,302,location="https://other.invalid/"+LINK)["wechat"])
        self.assertEqual(ci.canonical("https://mp.weixin.qq.com/s?token=123"),("",False))

    def test_fragment_text_and_image_only(self):
        source=('<html><body><p>导航</p><div class="xx article-content">'
                '<div><span>一段完整的叙述。</span></div>'
                '<p>负责人 13900000000</p><div><p>'+("同学们一起上台。"*20)+'</p></div>'
                '<script>alert("未执行")</script></div></body></html>').encode()
        result=ci.article(source)
        self.assertEqual(len(result),2)
        self.assertNotIn("导航",str(result))
        self.assertNotIn("未执行",str(result))
        self.assertNotIn("13900000000",str(result))
        self.assertEqual(ci.article(b'<div class="article-content"><img src="x.png"></div>'),[])

    def test_serial_fetch_id_dedup_and_incremental_update(self):
        requests=[]
        def fetch(q):
            requests.append(q)
            if q=="":
                return 200,page("999","998"),""
            if q=="&page=1":
                return 200,page("998","997"),""
            return 302,b"",LINK
        first=ci.collect(fetch,2)
        self.assertEqual(len(first),3)
        self.assertEqual(requests,["","&object_id=999","&object_id=998","&page=1","&object_id=997"])
        requests.clear()
        self.assertEqual(ci.collect(fetch,2,first),first)
        self.assertEqual(requests,["","&page=1"])
        self.assertRaises(ValueError,ci.collect,fetch,11)
        self.assertRaises(ValueError,ci.collect,fetch,2,first,catalog=ci.HISTORY)
        with TemporaryDirectory() as d:
            dest=Path(d)/"new"
            result=ci.export(first,dest)
            self.assertEqual(result["去重链接"],1)
            self.assertFalse((dest/"官网文字.jsonl").read_text())
            self.assertEqual((dest/"微信原文链接.txt").read_text().strip(),LINK)
            self.assertIn("&lt;俱乐部&gt;", (dest/"社团活动目录.html").read_text())
            self.assertRaises(FileExistsError, ci.export, first,dest)
            self.assertRaises(ValueError, ci.export, [dict(first[0],source="file:///tmp/tmp")],dest/"bad")
            self.assertRaises(ValueError, ci.export, [dict(first[0],wechat="javascript:alert(1)")],dest/"bad")

    def test_mixed_catalog_not_external_and_counts_deduplicated(self):
        a = ci.listing(page('975'))[0]
        b = dict(a, id='976', source=ci.HISTORY+'&object_id=976')
        blocks=('<div class="article-content"><p>'+('一件有趣的作品。'*24)+'</p></div>').encode()
        items=[ci.record(row,200,blocks) for row in (a,b)]
        with TemporaryDirectory() as temp:
            dest=Path(temp)/'series'
            results=ci.export(items,dest)
            self.assertEqual(results['去重站内文字'],1)
            reader=(dest/"社团活动目录.html").read_text()
            self.assertIn('data-channel="1"',reader)
            self.assertIn('早期社团风采',reader)
            self.assertNotIn('{{',reader)
            for key, val in [('date','<script>'),('fingerprint','mismatch'),('kind','微信链接')]:
                self.assertRaises(ValueError,ci.export,[dict(items[0],**{key:val})],Path(temp)/key)

    def test_cannot_fetch_arbitrary_page(self):
        from types import SimpleNamespace
        with patch("subprocess.run",return_value=SimpleNamespace(returncode=0,stdout=b"\n404|")) as run:
            public=ci.PublicIndex()
            self.assertRaises(ValueError,public,"&url=https://other.invalid")
            self.assertRaises(ValueError,public,"&page=9&unsafe")
            self.assertRaises(ValueError,public.request,"https://mp.weixin.qq.com/s/")
            self.assertRaises(ValueError,ci.PublicIndex,"https://other.invalid")
            run.assert_called_once()
