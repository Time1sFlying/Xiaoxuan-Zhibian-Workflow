import unittest
from unittest.mock import patch
from model import bailian

class ConfigTest(unittest.TestCase):
    def test_key_only(self):
        with patch.object(bailian,'KEY',''),patch.object(bailian,'WORKSPACE',''),patch.object(bailian.getpass,'getpass',return_value='mock'),patch('builtins.input',side_effect=AssertionError):
            bailian.configure()
            for path in ['/compatible-mode/v1/chat/completions','/api/v1/services/aigc/multimodal-generation/generation']:
                self.assertEqual(bailian.endpoint(path),'https://dashscope.aliyuncs.com'+path)

    def test_local(self):
        with patch.object(bailian,'KEY',''),patch.object(bailian.getpass,'getpass',return_value=''):
            bailian.configure()
            self.assertFalse(bailian.enabled())

    def test_workspace(self):
        with patch.object(bailian,'KEY','mock'),patch.object(bailian,'WORKSPACE','ws-test'):
            self.assertEqual(bailian.endpoint('/x'),'https://ws-test.cn-beijing.maas.aliyuncs.com/x')
