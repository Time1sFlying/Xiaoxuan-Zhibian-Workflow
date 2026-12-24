import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from model import center


class Reflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out=patch.object(center,'OUT',Path(tmp.name))
        self.root=out.start()
        self.addCleanup(out.stop)
        for target in ('model.center.ask','model.painting.generate','urllib.request.urlopen'):
            mock=patch(target,side_effect=AssertionError('No network'))
            stub=mock.start()
            self.addCleanup(mock.stop)
            self.addCleanup(stub.assert_not_called)
        self.src=center.create(dict(theme='garden',facts=dict(mode='预告',confirmed=True,
            account='摄影社',name='校内摄影作品展',date='12月6日 14:00',place='报告厅',
            detail='摄影交流活动',signup='参加方式请查看社团通知。'*12)))
        self.folder=self.root/self.src['id']

    def test_replay_and_replace(self):
        original=(self.folder/'hero.png').read_bytes()
        x=center.reflow(dict(id=self.src['id'],theme='orbit'))
        self.assertEqual(x['copy'],self.src['copy'])
        self.assertNotEqual(x['palette'],self.src['palette'])
        self.assertEqual((self.root/x['id']/'hero.png').read_bytes(),original)
        self.assertIn('poster',x['available'])
        replacement=base64.b64encode((center.ROOT/'themes/lake.png').read_bytes()).decode()
        y=center.reflow(dict(id=x['id'],image=replacement,articleOnly=True))
        self.assertNotIn('poster',y['available'])
        self.assertIn('word',y['available'])
        self.assertNotEqual((self.root/y['id']/'hero.png').read_bytes(),original)
        self.assertEqual((self.folder/'hero.png').read_bytes(),original)

    def test_legacy_and_reject_changes(self):
        audit=self.folder/'审核.json'
        data=json.loads(audit.read_text(encoding='utf8'))
        data.pop('request_hash')
        audit.write_text(json.dumps(data),encoding='utf8')
        result=center.reflow(dict(id=self.src['id'],articleOnly=True))
        self.assertEqual(result['copy'],self.src['copy'])
        (self.folder/'稿件.json').write_text('{}')
        with self.assertRaises(ValueError):
            center.reflow(dict(id=self.src['id']))
        with self.assertRaises(ValueError):
            center.reflow(dict(id='../bad'))
