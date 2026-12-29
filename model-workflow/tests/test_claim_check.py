from unittest import TestCase
from model import claim_check, line_edit, guided_draft, drafts

MAIL="展厅里摆着七封校友来信。志愿者从其中两封背面认出了同一个地址。"
ROOM="讲解员要在展柜前试讲一段，引导员要陪第一次来的观众走一遍路线。"


class ClaimTests(TestCase):
    def test_difference_bound_and_duration_are_not_interchangeable(self):
        duration="一段只有十五秒，另一段长了两秒。"
        for problem,source in [("另一段两秒",duration),("另一段十七秒",duration),("短了两秒",duration),
                               ("迟到半小时","比原定晚半小时。"),("播出十秒","每段不得超过十秒。"),
                               ("跑了三公里","赛道比去年长了三公里。"),
                               ("录音时长 12 秒","时长不超过 12 秒。")]:
            self.assertTrue(claim_check.issue(problem,source),problem)
        for line,source in [("十五秒",duration),("另一段长了两秒",duration),
                            ("时长两秒","每段时长两秒。"),("相差3厘米","两次相差 3 厘米。"),
                            ("播出时间至少两分钟","播出时间至少两分钟。")]:
            self.assertFalse(claim_check.issue(line,source),line)

    def test_exclusive_roles_and_duration_differences_survive_full_writer(self):
        for mode,src,bad in [
                ("预告","新社员可以在休息区练习给岩鞋刷粉。岩壁上的清洁工作只由老队员进行。",
                 "新社员可以在休息区练习给岩鞋刷粉。老队员负责岩壁清洁。"),
                ("通知","钥匙只允许本组同学借用。交还时间还没确定。",
                 "钥匙可以借用。交还时间还没确定。"),
                ("回顾","同学录了两段口哨声。一段只有十五秒，另一段长了两秒。最后用了较短的一段。",
                 "同学录了两段口哨声。一段只有十五秒，另一段两秒。最后用了较短的一段。"),
                ("回顾","同学们一起看了一场短片，聊了很久。",
                 "同学们一起看了一场十五分钟的短片，聊了很久。")]:
            with self.subTest(mode=mode,text=src):
                f=dict(mode=mode,name="往事小会",detail=src,place="活动室",date="周六",account="同学会",
                       event_id="fiction",required=[],credits={},confirmed=True,signup="在活动主页报名。")
                good=drafts.normalize(f,dict(body=src),[])
                self.assertNotIn("body",guided_draft.guard_copy(f,good)[1])
                restored,flags=guided_draft.guard_copy(f,dict(good,body=bad))
                self.assertIn("body",flags)
                self.assertIn(src,restored["body"].replace("\n",""))

    def test_quantity_must_belong_to_this_object(self):
        for bad,proof in (("两处地址",MAIL),("两处地址",MAIL+"桌上有两处痕迹。"),
                          ("三种设备","三种材料由两台设备处理。"),("十名同学","确认二十名同学参加。"),
                          ("两棵树，一张画","自己挑一棵树写生，画纸和树放在同一张照片里。"),
                          ("两封回信","两封家书用一张纸改写成一封回信。")):
            with self.subTest(bad=bad):
                self.assertTrue(claim_check.issue(bad,proof))
        for s in ("七封校友来信","两封背面，同一个地址","志愿者认出了同一个地址"):
            self.assertFalse(claim_check.issue(s,MAIL),s)

    def test_action_actor_and_place_cannot_be_taken_from_nearby_labels(self):
        name="田野社·两棵树之间"
        public="参与者可以挑一棵树写生。"
        self.assertFalse(line_edit.caption("来两棵树之间写生",name+"\n"+public,"poster","","预告"))
        self.assertTrue(line_edit.caption("来两棵树之间写生",name+"\n"+"请到两棵树之间写生。","poster","","预告"))
        self.assertTrue(claim_check.issue("引导员在展柜前试讲",ROOM))
        self.assertTrue(claim_check.issue("展柜前试讲，路线里陪跑",ROOM))
        self.assertFalse(claim_check.issue("讲解员在展柜前试讲",ROOM))
        self.assertTrue(claim_check.issue("工作人员整理旧票根","整理银幕两边的旧票根。只有工作人员可以拆封。"))
        self.assertFalse(claim_check.issue("工作人员整理旧票根","工作人员将整理旧票根。"))
        self.assertTrue(claim_check.issue("下周换个颜色","这周给布换个颜色。下周凭编号取回。"))
        self.assertFalse(claim_check.issue("下周取回","下周凭编号取回。"))

    def test_quantity_scope_modality_and_roles(self):
        for claim,material in (
                ("两张地铁票","桌上有两张地图和一张地铁票。"),
                ("三种纸板","收集了三种纸张和两种纸板。"),
                ("拆封","只要下雨就暂停拆封。"),
                ("志愿者可以拆封","志愿者不得拆封。"),
                ("领队会讲解","领队未经允许不能讲解。"),
                ("老师会试读","试读后把稿子交给老师。"),
                ("在教室里读地图","如果下雨，就在教室里读地图。"),
                ("可以入场","只有取得回执，才可以入场。"),
                ("参与拍摄","得到同意后才可以参与拍摄。")):
            with self.subTest(claim=claim):
                self.assertTrue(claim_check.issue(claim,material))
        for claim,material in (
                ("如果下雨，就在教室里读地图","如果下雨，就在教室里读地图。"),
                ("两张地图","今天有两张地图。"),
                ("社员染色","染色由社员完成。"),
                ("小组可以拆封","前两天禁止拆封。现在小组可以拆封。")):
            self.assertFalse(claim_check.issue(claim,material))

    def test_imported_copy_checks_all_fields_individually(self):
        f=dict(mode="回顾",name="校史馆·旧信",detail=MAIL,place="校史馆一楼",date="上周五",account="校史馆",
               event_id="fiction",required=[],credits={},confirmed=True)
        base=drafts.normalize(f,dict(body=MAIL),[])
        for field,text in (('title','志愿者认出了两处地址'),('summary','这次找到了两处地址。'),
                           ('title_options',['两处地址｜校史馆·旧信']),
                           ('poster',base["poster"].replace('校园回顾','两处地址'))):
            with self.subTest(field=field):
                draft=dict(base,**{field:text})
                edited,marks=guided_draft.guard_copy(f,draft)
                self.assertIn(field,marks)
                self.assertNotIn("两处地址",str(edited))
                self.assertEqual(edited["body"],base["body"])
