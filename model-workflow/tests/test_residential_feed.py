from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from model import residential_feed as feed, voice

TITLE="观通｜小景写生课"
STAMP="2026-04-11"
LINK=feed.HOST+"/activity_info/id-34.html"


def index(p=1):
    link='<a class="newsItem item" href="{}"><div class="newsText"><span>'+TITLE+'</span><b> | '+STAMP+'</b></div></a>'
    return ('<title>活动中心</title><a class="on fanYe_a">'+str(p)+'</a>'+
            ''.join(link.format(t) for t in ["/activity_info/id-34.html"]*2+[
                "https://example.org/activity_info/id-42.html","//others/activity_info/id-9.html",
                "/activity_info/id-12.html?something","/news_info/id-34.html"]))


def article(content):
    return (f'<title>{TITLE}</title><div class="hzTit">{TITLE}<span>发布时间：{STAMP}</span></div>'
            f'<div class="newsDet_con">{content}</div>')


class Residential(TestCase):
    def test_nested_markup_and_footer_have_one_reading_order(self):
        markup=article('<p>哪一种<span>灰</span>，<br>适合今天的天空？'
                       '<section><p>自己试一试。</p></section></p>'
                       '<img src="https://other/image"><p>二维码在这</p><div class="inner">不抓导航</div>'
                       '<script>脚本内容</script><p>电话 188 0000 1111</p><p>联系 fake@example.test</p>'
                       '<p hidden>隐藏内容</p><footer><img>页尾</footer><p>文 | 作者</p>')
        lines,n=feed.details(markup,TITLE,STAMP)
        self.assertEqual(lines,["哪一种灰，","适合今天的天空？","自己试一试。"])
        self.assertEqual(n,1)
        self.assertEqual(voice.first_sentence(lines),"哪一种灰，适合今天的天空？")
        self.assertEqual(voice.first_sentence(["水彩课","你常画画吗？"]),"水彩课")
        self.assertEqual(voice.first_sentence(["天气好。是啊，","准备好了吗？"]),"天气好。")
        self.assertEqual(voice.first_sentence(["画纸，","时间 5 月 12 日"]),"画纸，")

    def test_only_public_paths_and_cached_nonempty_with_matching_title(self):
        calls=[]
        def get(u):
            calls.append(u)
            if u==LINK:
                return article("<p>绘画活动简讯。</p>")
            return index(1 if u==feed.url(1) else 2)
        rows=list(feed.gather(get,2))
        self.assertEqual(calls,[feed.url(1),LINK,feed.url(2)])
        self.assertEqual((len(rows),rows[0]["kind"],rows[0]["column"]),(1,"短信息","观通"))
        calls.clear()
        self.assertEqual(rows,list(feed.gather(get,1,rows)))
        self.assertEqual(calls,[feed.url(1)])
        with TemporaryDirectory() as tmp:
            self.assertEqual(dict(feed.save(rows,Path(tmp)/"events")),{"短信息":1})
        for changes in (dict(title="来同学校"),dict(source=LINK+"?"),dict(han=300),
                        dict(date="2024-02-30"),dict(blocks=["换掉了标题"])):
            with self.assertRaises(ValueError):
                feed.validate(dict(rows[0],**changes))
        with self.assertRaises(ValueError):
            feed.profile(rows,"观通",[LINK])

    def test_changed_day_or_title_and_nonmatching_page(self):
        for n in [0,-1,11,True,"1"]:
            with self.assertRaises(ValueError):
                feed.url(n)
        with self.assertRaises(ValueError):
            list(feed.listing(index(1),2))
        for changes in [("灰",STAMP),(TITLE,"2026-02-05")]:
            with self.assertRaises(ValueError):
                feed.details(article("今天"),*changes)
        for html,description in [("<img>","仅图片标签"),("","未取到中文")]:
            records=list(feed.gather(lambda u:article(html) if u==LINK else index()))
            self.assertEqual(records[0]["kind"],description)

    def test_spanning_openers_are_counted_once(self):
        documents=["\n".join([f"你见过{a}，",f"{b}吗？",tail,"欢迎来参加这周的观察小组。"])
                   for a,b,tail in [("池塘里的水草","被小鱼推开","生物社和同学在荷塘东岸寻找水草下的小鱼，看看它往哪边游。"),
                                   ("一件旧衬衫","沿着袖口开了线","我们拆开线头，观察布料的走向。把第一针藏在口袋的背面。"),
                                   ("一整排树","在雪夜里发出不同的声音","听听树叶落在地上的声音，和录音带里一百天前的旧声音作对照。")]]
        c,_=voice.learn(documents,"预告")
        self.assertEqual(c["hits"]["首句提问"],3)
        self.assertEqual(voice.reference(c,"预告")["opening"],"疑问")
