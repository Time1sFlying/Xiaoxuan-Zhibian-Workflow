"""Only synthetic plans. Exercise the same public fields as the studio UI."""

from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from model import center, editorial, painting, plan_test
from model.demo import SAMPLE

PAPER = """寄一封春天
——社团明信片交换工作坊
一、活动信息
活动时间：2020 年 3 月 5 日（周四）15:00—16:00
活动地点：学生活动室
活动人数：预估 18 人（面向全校学生跨院系招募，工作人员 2 人不计入）
主办方：青禾书信社
报名方式：问卷星填写表单，名额 18 人，以确认邮件为准。
报名截止：3 月 2 日
二、活动流程
从一张空白的明信片开始。材料由社团提供。
1. 准备：工作人员到场布置会场。
2. 手绘：每人在卡纸上画出校园里的一处风景。
3. 交换：交换明信片并写下一句留言。
4. 约定：允许旁听，可以不分享。
5. 撤场：经费报销，联系人 13800000000。
三、其他事项
素拓网认定另行核实。"""


def form(text=PAPER):
    fields = center.extract(text, False)
    return dict(fields, confirmed=True, mode='预告')


class AutoPlanTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for target in ('model.center.ask','model.painting.generate','urllib.request.urlopen'):
            mock = patch(target, side_effect=AssertionError('Unexpected paid call'))
            stub = mock.start()
            self.addCleanup(mock.stop)
            self.addCleanup(stub.assert_not_called)

    def test_single_explicit_date(self):
        today = date(2026, 1, 1)
        for value in ('2025 年 12 月 1 日（周一）18:30—20:30', '2025-12-31', '2025/3/1'):
            self.assertTrue(editorial.is_past(dict(mode='预告', date=value), today))
            self.assertFalse(editorial.is_past(dict(mode='回顾', date=value), today))
        for value in ('2026-01-01','2028 年 12 月 6 日','3月1日','2025年2月30日',
                      '2025年12月1日至2026年1月20日', '2025年3月待定'):
            self.assertFalse(editorial.is_past(dict(mode='预告', date=value), today))

    def test_distinguish_eligibility_and_staff(self):
        fields = form()
        self.assertEqual(fields['audience'], '全校学生')
        self.assertTrue(fields['credit_check'])
        self.assertIn(editorial.DUAL, fields['checks'])
        for key, field in [('活动对象：仅限社员', 'audience'), ('报名截止时间：3 月 3 日', 'deadline')]:
            conflict = form(PAPER+'\n'+key)
            self.assertEqual(conflict[field], '')
            self.assertTrue(any('多种' in s for s in conflict['checks']))

    def test_reader_first_and_reflow(self):
        f = form()
        item = center.create(dict(facts=f), store=self.root)
        self.assertEqual(item['theme'], 'desk')
        self.assertEqual(item['palette']['layout'], 'invite')
        self.assertTrue(item['frontloaded'])
        self.assertEqual(item['provider'], '本地策划案改写')
        self.assertIn(editorial.PAST, item['warnings'])
        self.assertIn(editorial.DUAL, item['warnings'])
        copy = item['copy']
        self.assertEqual(len(set([copy['title'], *copy['title_options']])), 3)
        self.assertFalse(copy['summary'].endswith('…'))
        self.assertEqual(copy['body'].count(f['name']), 1)
        for val in ['工作人员', '布置会场', '报销', '13800000000', '素拓网', '学分', '撤场', '纸的两面']:
            self.assertNotIn(val, str(copy))
        for value in ('可以不分享', '卡纸', '交换明信片', '材料由社团提供', editorial.ARCHIVE):
            self.assertIn(value, copy['body'])
        doc = Document(self.root/item['id']/'秀米带图稿.docx')
        content = '\n'.join(p.text for p in doc.paragraphs)
        self.assertLess(content.index(f['signup']), content.index('交换明信片'))
        for key in ('name','date','place','signup','audience','deadline'):
            self.assertIn(f[key], content)
        new = center.reflow(dict(id=item['id'],layout='journal',articleOnly=True), store=self.root)
        self.assertEqual(copy, new['copy'])
        self.assertIn(editorial.DUAL, new['warnings'])
        self.assertIn(editorial.PAST, new['warnings'])

    def test_art_brief_contains_objects_only(self):
        f = form()
        self.assertEqual(editorial.desk_scene(f), 'note')
        prompt = painting.prompt(f, '')
        self.assertIn('画纸', prompt)
        for key in ('name','account','date','audience','place','signup','deadline'):
            self.assertNotIn(f[key], prompt)
        for marker in ('13800000000','报销','素拓网','学分','校园里的一处风景'):
            self.assertNotIn(marker, prompt)
        trail = dict(f, name='画出旅程', detail='在画纸上画出旅途中的风景。')
        self.assertEqual(editorial.desk_drawing(trail), 'trail')
        self.assertNotIn('递纸', painting.prompt(trail,''))
        self.assertEqual(editorial.desk_scene(dict(name='读诗',detail='欣赏诗词')), None)

    def test_activity_with_limits_after_four_steps(self):
        f = dict(form(), name='周末摄影漫步', detail='''试着用取景框记录日常。
1. 观察路面的光影。
2. 用相机练习构图。
3. 拍下一个行走的背影。
4. 互相交流照片。
5. 展示相片。
6. 温馨提示：需自备相机。遇雨延期。
7. 撤场：物料清点。''')
        copy = editorial.compose(f)
        self.assertEqual(editorial.desk_scene(f), None)
        self.assertIn('需自备相机。', copy['body'])
        self.assertIn('遇雨延期。', copy['body'])
        self.assertNotIn('物料清点', str(copy))
        for mode in ('回顾','通知'):
            self.assertFalse(editorial.workshop(dict(f, mode=mode)))

    def test_same_auto_result_and_unchanged_input(self):
        source = self.root/'活动.docx'
        doc = Document()
        for line in PAPER.splitlines():
            doc.add_paragraph(line)
        doc.save(source)
        raw = source.read_bytes()
        out = self.root/'one'
        baseline = center.OUT
        expected = center.create(dict(facts=form()), store=self.root/'studio')
        with patch.object(center.bailian,'KEY','mock'):
            result = plan_test.run(source,out,picture=center.ROOT/'themes/lake.png')
        self.assertEqual(center.OUT, baseline)
        self.assertEqual(raw, source.read_bytes())
        self.assertEqual(result['默认生成']['文案校验值'], result['换图对照']['文案校验值'])
        before, after = out/'默认生成', out/'换图对照'
        self.assertEqual(json.loads((before/'稿件.json').read_text(encoding='utf8')), expected['copy'])
        self.assertEqual((before/'画面提示词.txt').exists(), False)
        self.assertFalse(list(out.rglob('project.json')))
        self.assertEqual((before/'稿件.json').read_bytes(), (after/'稿件.json').read_bytes())
        self.assertNotEqual((before/'hero.png').read_bytes(), (after/'hero.png').read_bytes())
        self.assertEqual((out/'画面提示词.txt').read_text(encoding='utf8'), expected['artPrompt'])
        with self.assertRaisesRegex(ValueError,'已存在'):
            plan_test.run(source,out)

    def test_leaf_transfers_without_borrowing_language(self):
        facts = form((SAMPLE/'长文案策划样例.md').read_text(encoding='utf8'))
        copy = editorial.compose(facts)
        self.assertEqual(editorial.desk_scene(facts), 'print')
        self.assertIn('滚墨', copy['body'])
        self.assertNotIn('朋友', str(copy))
        self.assertNotIn('匿名', str(copy))
        self.assertNotIn('分享', str(copy))
        for title in copy['title_options']:
            a, separator, b = title.partition('｜')
            if separator:
                self.assertNotEqual(a, b)
