import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from model import center, painting

class PaintingTests(unittest.TestCase):
    def test_generate_and_reuse(self):
        f=dict(name='校园音乐会',detail='合唱演出',date='5月4日',place='大礼堂',mode='预告',signup='线上登记',account='音乐社',confirmed=True)
        png=io.BytesIO()
        Image.new('RGB',(1536,1024),'#AA22AA').save(png,'PNG')
        url='https://dashscope-result-sh.oss-cn-shanghai.aliyuncs.com/result.png'
        data=dict(output=dict(choices=[dict(message=dict(content=[dict(image=url)]))]))
        with tempfile.TemporaryDirectory() as tmp,patch.object(center,'OUT',Path(tmp)),patch.object(painting.bailian,'WORKSPACE','test'),patch.object(painting.bailian,'KEY','dummy'),patch.object(painting,'open_url',side_effect=[io.BytesIO(json.dumps(data).encode()),io.BytesIO(png.getvalue())]) as api:
            info=center.create(dict(theme='auto',facts=f,paint=True,direction='拼贴画'))
            req=api.call_args_list[0].args[0]
            self.assertEqual(req.get_header('Authorization'),'Bearer dummy')
            self.assertIn('test.cn-beijing.maas.aliyuncs.com/',req.full_url)
            brief=json.loads(req.data)['input']['messages'][0]['content'][0]['text']
            self.assertIn('合唱演出',brief)
            self.assertIn('拼贴画',brief)
            self.assertNotIn('线上登记',brief)
            folder=Path(tmp)/info['id']
            for file in center.FILES.values():
                self.assertTrue((folder/file).exists())
            self.assertTrue(info['painted'])
            with Image.open(folder/'hero.png') as im:
                self.assertEqual(im.getpixel((0,0)),(170,34,170))
            revised=center.create(dict(theme=info['theme'],facts=f,previous=info['id'],copy=info['copy']))
            self.assertEqual(api.call_count,2)
            self.assertEqual((folder/'hero.png').read_bytes(),(Path(tmp)/revised['id']/'hero.png').read_bytes())
    def test_no_silent_fallback(self):
        with patch.object(painting.bailian,'KEY',None):
            with self.assertRaises(ValueError):
                painting.generate({},'')
