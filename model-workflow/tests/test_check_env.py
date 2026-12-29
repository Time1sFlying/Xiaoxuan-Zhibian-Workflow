from unittest import TestCase
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from model import check_env


class Readiness(TestCase):
    def test_range_and_versions(self):
        for version in ("5.2","5.2.0","6.0.12"):
            self.assertTrue(check_env.compatible(version,">=5.2,<7"))
        for version in ("7.0","5.1.99","unknown"):
            self.assertFalse(check_env.compatible(version,">=5.2,<7"))
        self.assertFalse(check_env.compatible("22.9",">=22.12"))
        self.assertTrue(check_env.compatible("23.0",">=22.12"))

    def test_diagnostic_distinguishes_node_and_optional_png(self):
        with patch.object(check_env.shutil,"which",return_value=None):
            self.assertIn("Node.js",check_env.drawings_check()[0][0])
        with patch.object(check_env,"drawings_check",return_value=(["缺少图片工具"],"23.1")), \
             patch.object(check_env,"python_check",return_value=[]), redirect_stdout(StringIO()) as output:
            with patch("sys.argv",["check_env"]):
                self.assertEqual(check_env.main(),1)
            with patch("sys.argv",["check_env","--launch"]):
                self.assertEqual(check_env.main(),0)
            self.assertIn("缺少图片工具",output.getvalue())

    def test_missing_python_dependency_gives_the_correct_interpreter(self):
        with patch.object(check_env.metadata,"version",side_effect=check_env.metadata.PackageNotFoundError):
            info="\n".join(check_env.python_check())
        self.assertIn("python-docx",info)
        self.assertIn(check_env.sys.executable,info)
        self.assertIn("model/requirements.txt",info)
