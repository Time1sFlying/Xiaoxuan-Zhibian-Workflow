"""Keep the public bulletin, news pages and external links distinct, even across refreshes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import campus_feed as feed

PATH="/2026/1023/c62710a1729899/page.htm"
LINK="https://mp.weixin.qq.com/s/LF3lqMNJoZbyu29lZmJDAg"
TITLE="布艺社手作体验"
NAME=feed.HOST+PATH


def html(items=None,current=1,total=2):
    if items is None:
        items=[(LINK+"?scene=23",TITLE+" &amp; 摄影 &lt;合影&gt;"),(PATH,TITLE)]
    links=''.join(
        f'<li><a href="{url}"><div><p class="p1">{name}</p><p class="p2">2026-10-23</p></div></a></li>'
        for url,name in items)
    return (f'<html><title>活动预告</title><ul class="list-ul">{links}</ul>'
            f'<em class="curr_page">{current}</em><em class="all_pages">{total}</em></html>').encode()


def announcement(title=TITLE):
    return (f'<html><title>{title}</title><div class="wp_articlecontent">'
            '<p>一、活动时间</p><p>14:10—15:20</p><p>二、活动地点</p><p>学校图书馆二楼研讨间</p>'
            '<p>本次手作体验面向所有在校同学。请带好自己的材料。</p>'
            '<p>文：撰稿人</p><p>联系方式：无</p><p>报名请发给 fake@example.com</p>'
            '<p>请扫码登记二维码</p><script>不能出现在署名中</script></div></html>').encode()


class Bulletin(TestCase):
    def test_lists_are_bounded_and_wechat_is_never_fetched(self):
        visited=[]
        def get(url):
            visited.append(url)
            if url==NAME:
                return announcement()
            return html(current=len(visited))
        result=list(feed.bodies(get,list(feed.directory(get,"events",2))))
        self.assertEqual(visited,[feed.listing_url("events"),feed.listing_url("events",2),NAME])
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]["wechat"],LINK)
        self.assertEqual(result[0]["blocks"],[])
        self.assertEqual(result[1]["kind"],"站内文字")
        self.assertIn("14:10—15:20",result[1]["blocks"])
        self.assertIn("站内预告",result[1]["note"])
        self.assertNotRegex("".join(result[1]["blocks"]),r"撰稿人|二维码|联系方式|fake@|不能出现")
        with TemporaryDirectory() as d:
            folder=Path(d)/"test"
            stats=feed.export(result,folder)
            self.assertEqual(stats["站内预告条数"],1)
            self.assertEqual(stats["站内新闻条数"],0)
            self.assertEqual(stats["去重链接"],1)
            screen=(folder/"社团活动目录.html").read_text(encoding="utf8")
            self.assertIn("国际教育学院",screen)
            self.assertIn("&lt;合影&gt;",screen)
            self.assertNotIn("体艺部",screen)
            self.assertNotIn("{{",screen)
        refreshed=list(feed.bodies(lambda *_:self.fail("duplicate"),feed.listing(html(),"events",1)[0],result))
        self.assertEqual(result,refreshed)

    def test_only_matching_public_chinese_articles(self):
        for path in ["http://other.invalid",NAME+"?src=old","https://iczu.zju.edu.cn.xx/"+PATH,
                     "/news/campus","/2026/1012/c73738a1723200/page.htm",LINK.replace("qq.com","qq.com.other")]:
            self.assertEqual(feed.listing(html([(path,TITLE)]),"events",1)[0],[])
        self.assertEqual(feed.listing(html([(PATH,"研究生申请安排")]),"events",1)[0],[])
        self.assertRaises(ValueError,feed.listing,html(),"events",2)
        self.assertRaises(ValueError,feed.listing,html(),"news",1)
        self.assertRaises(ValueError,feed.listing_url,"news",11)
        self.assertRaises(ValueError,feed.listing_url,"events",-1)
        items=feed.listing(html([(PATH,TITLE)]),"events",1)[0]
        for raw in [b"",announcement("另一个工作坊"),b"<div>no body</div>"]:
            self.assertEqual(list(feed.bodies(lambda url:raw,items))[0]["kind"],"待核")

    def test_previous_file_cannot_redirect_or_invent_wechat_text(self):
        wx,item=feed.listing(html(),"events",1)[0]
        for bad in [dict(item,source="https://other.invalid"),dict(item,catalog="invalid"),
                    dict(item,id="1"),dict(item,blocks=["假稿"]),dict(wx,kind="站内文字"),
                    dict(wx,source=NAME),dict(wx,wechat=LINK+"?secret=1")]:
            self.assertRaises(ValueError,feed.validate,bad)
        self.assertRaises(ValueError,feed.export,[wx,wx],Path("unused"))

    @patch.object(feed.PublicReader,"request")
    def test_robots_redirect_and_service_errors(self,request):
        request.return_value=(200,"User-agent: *\nDisallow: /2026/\n")
        fetch=feed.Reader()
        for url in (NAME,LINK,"https://other.invalid"):
            self.assertRaises(ValueError,fetch,url)
        self.assertEqual(request.call_count,1)
        request.return_value=(302,"no")
        self.assertEqual(fetch(feed.listing_url("events")),b"")
        request.return_value=(429,"")
        self.assertRaises(ValueError,fetch,feed.listing_url("news"))
        self.assertRaises(ValueError,feed.Reader)
