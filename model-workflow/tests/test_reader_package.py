"""Evidence, style and practical constraints across the whole short article."""
from unittest import TestCase
from model import drafts, guided_draft, reader_caption, reader_copy, review


def facts(detail,**other):
    base=dict(mode="预告",name="街角观察队·第二期",account="青禾观察队",detail=detail,
              date="2030 年 3 月 2 日（周六）15:00—17:00",event_id="fiction",credits={},
              place="文化楼 201 室",confirmed=True,demo=True,required=[])
    base.update(other)
    if base["mode"]=="预告":
        base.setdefault("signup","填表后收到确认邮件方可入场。")
    return base


def article(text,style="",**options):
    f=facts(text,**options)
    safe=guided_draft.public_material(f)
    raw=drafts.normalize(safe,dict(body=drafts.local_body(safe)),[])
    return guided_draft.arrange(safe,raw,material_layout="feature",style=style)


class Package(TestCase):
    def test_short_poster_can_reuse_a_scene_instead_of_the_article_type(self):
        from model import excerpts
        for text in ("两张纸叠在一起，拼出一只燕子。","广场上画着三条蓝线。",
                     "第一次来排练的同学只听第一节。","遇雨改听去年的现场录音。"):
            f=facts(text)
            self.assertEqual(excerpts.reserve_detail(f,text)[0],text[:-1])
            self.assertFalse(excerpts.reserve_detail(dict(f,past_event=True),text)[0])
            for case in ("原本"+text,"如果老师能到，"+text,text+"上述安排已取消。"):
                self.assertFalse(excerpts.reserve_detail(facts(case),text)[0])
        s="第一节，三位同学轮流在讲台上朗读短文。"
        f=facts(s,mode="回顾")
        self.assertEqual(excerpts.reserve_detail(f,s)[0],"第一节，三位同学轮流朗读短文")
        self.assertFalse(excerpts.reserve_detail(f,s,True)[0])
        self.assertFalse(excerpts.reserve_detail(facts(s),s)[0])
        for text in (s.replace("讲台","食堂"),s.replace("朗读","准备朗读"),s.replace("朗读","没有朗读")):
            self.assertFalse(excerpts.reserve_detail(facts(text,mode="回顾"),text)[0])

    def test_direct_style_and_tense(self):
        first="参与者将在排练室内进行试唱。"
        more="每人有三次机会，选其中一条留档。只有本人授权的录音才能上传。"
        out,trace=article(first+more,"请直接从活动内容写起。")
        self.assertIn("你会在排练室里试唱。",out["body"])
        self.assertIn("每人有三次机会",out["summary"])
        self.assertIn("试唱，每人有三次机会",out["poster"])
        self.assertNotIn("时间",out["body"].split("试唱。")[1].partition("机会")[0])
        for style in ("第三人称","正式","保留原文","照录原句"):
            out,_=article(first+more,style)
            self.assertIn(first,out["body"])
        for line in ("参与者将在规定时间内进行试唱。","参与者将在老师同意后到排练室内进行试读。",
                     "如果天气好，参与者将在排练室内进行试唱。","参与者可在场馆内进行试讲。"):
            self.assertFalse(reader_caption.setting(line))

    def test_single_action_obeys_user_and_keeps_constraints(self):
        brief="整理桌上的旧地图，按月份排好。遇到破损的地图请留在信封里。只有工作人员可以拆封。"
        style="不提问，直接从活动内容写起。"
        out,trace=article(brief,style)
        self.assertEqual(trace["order"][0],"正文1")
        self.assertEqual(out["summary"],brief.split("。")[0]+"。")
        self.assertIn("整理桌上的旧地图",out["poster"])
        self.assertNotIn("工作人员整理",out["poster"])
        for kw in (dict(deadline="周三晚上"),dict(signup="无需报名，直接到场。"),
                   dict(required=["破损"]),dict(detail="仅限研究生参加。")):
            item,log=article(brief+kw.pop("detail",""),style,**kw)
            self.assertLess(item["body"].index("**时间**"),item["body"].index("整理"))
        out,_=article(brief,"不提问，先写时间。")
        self.assertLess(out["body"].index("**时间**"),out["body"].index("整理"))

    def test_selectable_subject_is_never_a_place(self):
        plain="参与者可自行选择一棵树进行写生。"
        out,_=article(plain+"画纸可带回。")
        self.assertIn("写生时，你可以自己挑一棵树。",out["body"])
        self.assertIn("挑一棵树来写生",out["poster"])
        for msg in ("参与者可自行选择一棵获准后才开放的树进行写生。","参与者可自行选择一棵树进行写生，必须在课前完成。"):
            self.assertEqual(reader_copy.familiar(facts(msg),msg),msg)

    def test_notices_need_matching_start_time(self):
        line="周六排练推迟到下午三点开始。"
        out,_=article(line+"请过假的同学不用重复请假。",mode="通知")
        self.assertIn(line[:-1],out["poster"])
        for stamp in ("周六 14:30","周日 15:00","周六 03:00","周六 12:30—15:00","周六晚"):
            self.assertFalse(reader_caption.verified_shift(line,stamp))
        for prefix in ["原定","拟","并非","如有变动，","若遇雨，"]:
            self.assertFalse(reader_caption.verified_shift(prefix+line,"周六 15:00"))

    def test_retrospect_prefers_the_pair_and_not_a_staff_return(self):
        a="练习时，队员们对两次录音进行了回听。"
        p="第一遍，歌声和手鼓同时响起。第二遍，大家先听见了鼓声。"
        tail="结束后把录音笔还给了管理员。"
        out,trace=article(a+p+tail,mode="回顾")
        self.assertIn("练习时，队员们回听了两次录音。",out["body"])
        self.assertEqual(out["summary"],p)
        self.assertNotIn(tail,out["body"])
        for opts in (dict(mode="回顾",required=["录音笔"]),dict(mode="预告")):
            self.assertIn(tail,article(a+p+tail,**opts)[0]["body"])
        self.assertIn(tail,article(a+p+tail,"保留原文",mode="回顾")[0]["body"])

    def test_slot_not_general_consent(self):
        role="校对员要校对书稿，播音员要试读一段。"
        caption="两个岗位可同时报名"
        out,_=article(role+caption+"。暂不招募摄影。",name="小报招募")
        self.assertIn(caption,out["poster"])
        for other in ("两个岗位不可同时报名。","两个岗位可同时报名，须经双方同意。",caption+"。仅能择一。"):
            self.assertNotEqual(article(role+other,name="小报招募")[0]["poster"].splitlines()[1],caption)

    def test_verbatim_can_quote_one_unmodified_reader_action(self):
        act="先各自翻译一段广播，再把几种译法写在黑板上。"
        out,_=article(act+"不必上交手稿。","照录原句")
        self.assertIn(act,out["body"])
        self.assertEqual(out["poster"].splitlines()[1],"把几种译法写在黑板上")
        for variation in ("再把几种译法写在黑板上，须先经过同意。","只由老师把几种译法写在黑板上。"):
            self.assertNotEqual(article("先翻译一段广播，"+variation,"保留原文")[0]["poster"].splitlines()[1],
                                "把几种译法写在黑板上")

    def test_site_warning_without_inventing_a_route(self):
        material="助教会在白板上画出两条路线。看台只开放东侧，不进入球场。"
        note=review.site_note(facts(material))
        out,trace=article(material)
        self.assertIn("转场",note)
        self.assertIn(note,trace["manual"])
        self.assertIn(note,review.check(facts(material),out)["warnings"])
        self.assertNotIn("转场",str(out))
        for text in ("集合后前往操场。","现场播放录像。"):
            self.assertFalse(review.site_note(facts(text+material)))
        self.assertFalse(review.site_note(facts(material,place="球场边的看台")))

    def test_poster_and_summary_may_preserve_a_privacy_request(self):
        req="把愿意投稿的故事抄在信纸上，姓名和联系方式请留空。"
        out,_=article(req+"编辑会从中选一部分朗读。")
        self.assertIn("姓名和联系方式请留空",out["poster"])
        self.assertIn(req,out["summary"])
        bad="联系方式请留空，联系 editor@example.org。"
        self.assertFalse(reader_caption.suggested(facts(bad),[bad])[0])
# Pairs of clauses must stay together.
    def test_keep_condition_and_consent_before_minor_logistics(self):
        plan="前一晚根据天气决定是否出发，以领队在群里的消息为准。"
        for option in ("如果雨太大，就在教室里读地图。","如遇大风，改在室内画速写。"):
            out,_=article(plan+option)
            self.assertEqual(out["poster"].splitlines()[1],option[:-1])
            self.assertIn(plan,out["body"])
            self.assertIn(option,out["body"])
        for unsafe in ("如果下雨，可能在室内画速写。","如遇大雨，就在教室里读地图，须等领队确认。","如果下雨，就在教室里读待定。"):
            self.assertFalse(reader_caption.public_action(facts(unsafe),[unsafe])[0])
        line="把你愿意分享的一段回忆写在稿纸上，姓名请留空。"
        out,_=article(line)
        self.assertEqual(out["poster"].splitlines()[1],"写一段你愿意分享的回忆")
        self.assertIn(line,out["summary"])
        self.assertIn(line,out["body"])
        self.assertFalse(reader_caption.public_action(facts(line),[line],fixed=True)[0])
