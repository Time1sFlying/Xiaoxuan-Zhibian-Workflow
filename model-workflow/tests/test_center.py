import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from model import center

class CenterTest(unittest.TestCase):
    def test_ai(self):
        f=dict(name='春日音乐会',account='音乐社',mode='预告',date='4月10日',place='大礼堂',
               signup='社团内报名',detail='欣赏室内乐',confirmed=True)
        answer=dict(title='春日音乐会',summary='欣赏室内乐',body='春日音乐会，6人欣赏室内乐。',
                    poster='春日音乐会\n春日有声\n4月10日\n大礼堂\n社团内报名',theme='festival')
        with tempfile.TemporaryDirectory() as tmp, patch.object(center,'OUT',Path(tmp)), patch.object(center.bailian,'KEY','mock'), patch.object(center.bailian,'WORKSPACE','test'), patch.object(center.urllib.request,'urlopen') as http:
            http.return_value.__enter__.return_value.read.return_value=json.dumps(dict(choices=[dict(message=dict(content=json.dumps(answer)))]))
            result=center.create(dict(facts=f,ai=True,theme='auto',style='简明'))
            req=http.call_args.args[0]
            self.assertEqual(req.full_url,'https://test.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions')
            self.assertEqual(req.get_header('Authorization'),'Bearer mock')
            self.assertEqual(json.loads(req.data)['model'],'qwen-plus')
            self.assertIn('简明',json.loads(req.data)['messages'][1]['content'])
            self.assertEqual(result['theme'],'festival')
            self.assertTrue(any('6人' in w for w in result['warnings']))
            report=json.loads((Path(tmp)/result['id']/'审核.json').read_text(encoding='utf8'))
            self.assertEqual(report['errors'],[])
            self.assertTrue(any('6人' in w for w in report['warnings']))
            for name in center.FILES.values():
                self.assertTrue((Path(tmp)/result['id']/name).is_file(),name)
    def test_conflict(self):
        self.assertEqual(center.extract('时间：今天\n时间：明天',False)['date'],'')
    def test_unconfirmed(self):
        with self.assertRaises(ValueError):
            center.create({'facts':{}})
