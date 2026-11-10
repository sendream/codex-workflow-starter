import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'project/.agents/scripts'))
spec = importlib.util.spec_from_file_location('planning_hook', BASE / 'profiles/full/project/.agents/scripts/planning-hook.py')
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

class HookLifecycleTests(unittest.TestCase):
    def test_nonactive_states_are_distinguished(self):
        for state in ('complete', None, 'blocked', 'deferred', 'completed'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name in ('task_plan.md', 'findings.md'):
                    (root / name).write_text('# Task\n- Active task id: t1\n', encoding='utf-8')
                line = '' if state is None else f'- Lifecycle state: {state}\n'
                (root / 'progress.md').write_text('# Progress\n## Current Status\n- Active task id: t1\n' + line, encoding='utf-8')
                complete, message, _ = hook.completion_status_with_telemetry(root)
                if state in ('complete', None):
                    self.assertFalse(complete)
                    self.assertIn('lifecycle', message.lower())
                    for event in ('session-start', 'post-bash'):
                        self.assertIn('lifecycle', hook.event_message_with_telemetry(event, root)[0].lower())
                elif state in ('blocked', 'deferred'):
                    self.assertIn('paused', message.lower())
                    self.assertNotIn('terminal', message.lower())
                else:
                    self.assertTrue(complete)
                    self.assertIn('terminal', message.lower())

    def test_review_only_cannot_hide_invalid_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('task_plan.md', 'findings.md'):
                (root / name).write_text('# Task\n- Active task id: t1\n', encoding='utf-8')
            (root / 'progress.md').write_text('# Progress\n| Mode | review-only |\n## Current Status\n- Active task id: t1\n- Lifecycle state: complete\n', encoding='utf-8')
            self.assertFalse(hook.completion_status_with_telemetry(root)[0])
            for event in ('session-start', 'post-bash'):
                self.assertIn('invalid', hook.event_message_with_telemetry(event, root)[0].lower())

if __name__ == '__main__':
    unittest.main()
