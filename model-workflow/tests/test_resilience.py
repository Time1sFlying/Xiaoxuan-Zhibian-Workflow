import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from model import center

class ResilientDrafts(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out=patch.object(center,'OUT',Path(tmp.name))
        out.start()
        self.addCleanup(out.stop)
        self.data=dict(theme='auto',facts=dict(name='校园摄影漫步',date='12月6日',mode='预告',place='文化中心',account='学生会',signup='请在指定时间内通过组织提供的活动报名链接填写完整的报名资料并等待确认。'*5,detail='交流作品',confirmed=True))

    def test_real_long_fields_and_short_poster(self):
        self.data['facts']['name']='校园文化与艺术作品展示活动'*6
        self.data['facts']['account']='学生会宣传部门'*8
        self.data['facts']['place']='校区文化中心'*9
        self.data['copy']=dict(title='长标题\n下一行',body='一场 **交流，6人参与',poster='发现美好',extra=True)
        x=center.create(self.data)
        self.assertIn('double',x['available'])
        self.assertIn('word',x['available'])
        self.assertIn(self.data['facts']['signup'],x['copy']['body'])
        self.assertTrue(any('6人' in w for w in x['warnings']))

    def test_invalid_date_is_visible(self):
        self.data['facts']['date']='2月30日 25:10'
        result=center.create(self.data)
        self.assertTrue(any('时间可能无效' in w for w in result['warnings']))
        self.assertIn('poster',result['available'])

    def test_paint_failure(self):
        with patch.object(center.painting,'generate',side_effect=ValueError('模拟绘图超时')) as draw:
            x=center.create(dict(self.data,paint=True))
            self.assertIn('word',x['available'])
            self.assertNotIn('hero',x['available'])
            self.assertFalse(x['painted'])
            draw.assert_called_once()

    def test_word_failure(self):
        with patch('model.word.document',side_effect=ValueError('模拟 Word 失败')):
            x=center.create(self.data)
            self.assertIn('article',x['available'])
            self.assertIn('poster',x['available'])
            self.assertNotIn('word',x['available'])

    def test_render_failure(self):
        with patch('model.poster.render',side_effect=ValueError('access 文字过长')):
            x=center.create(self.data)
            self.assertIn('word',x['available'])
            self.assertIn('hero',x['available'])
            self.assertNotIn('poster',x['available'])

    def test_incomplete(self):
        with patch.object(center,'ask',side_effect=ValueError('不得发起请求')) as ask:
            x=center.create(dict(ai=True,facts=dict(name='艺术交流',mode='通知',confirmed=True)))
            self.assertEqual(x['provider'],'本地资料稿')
            self.assertIn('待确认',x['copy']['body'])
            self.assertTrue(any('通知事项' in v for v in x['warnings']))
            self.assertIn('poster',x['available'])
            ask.assert_not_called()

    def test_incomplete_with_a_real_notice_still_falls_back_on_connection_failure(self):
        with patch.object(center,'ask',side_effect=ValueError('模拟连接失败')) as ask:
            x=center.create(dict(ai=True,facts=dict(name='艺术交流',mode='通知',confirmed=True,
                                                     detail='本期展览临时取消，报名同学不用到场。')))
            self.assertIn('临时取消',x['copy']['body'])
            self.assertEqual(x['provider'],'本地资料稿')
            self.assertIn('待确认',x['copy']['body'])
            self.assertIn('poster',x['available'])
            ask.assert_called_once()
