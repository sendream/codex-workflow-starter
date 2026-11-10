import importlib.util
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'project/.agents/scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('closeout_signal_regression', SCRIPTS / 'validate-task-closeout.py')
closeout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(closeout)


class CloseoutArtifactSignalTests(unittest.TestCase):
    def test_canary_not_mirrored_is_not_a_container_image(self):
        self.assertFalse(closeout.has_release_artifact_signal('Canary未镜像：停止。', ''))

    def test_explicit_container_image_still_triggers(self):
        for wording in ('容器镜像', '镜像', '未镜像包', 'container image', 'release package'):
            with self.subTest(wording=wording):
                self.assertTrue(closeout.has_release_artifact_signal(wording, ''))


if __name__ == '__main__':
    unittest.main()
