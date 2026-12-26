"""Protect the Actions graph's failure boundaries and publication gates."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class CIStageTests(unittest.TestCase):
    def test_staged_graph_blocks_publication_on_consumer_failure(self):
        files = list((ROOT / '.github/workflows').glob('*core.yml')) + [ROOT / '.github/workflows/validate-apple-release-pipeline.yml']
        for path in files:
            with self.subTest(workflow=path.name):
                parsed = subprocess.run(['ruby', '-rjson', '-ryaml', '-e',
                                         'puts JSON.generate(YAML.load_file(ARGV[0]))', str(path)],
                                        check=True, capture_output=True, text=True)
                jobs = json.loads(parsed.stdout)['jobs']
                self.assertTrue({'verify', 'resolve', 'build', 'consumers', 'summary'} <= jobs.keys())
                self.assertEqual(jobs['summary']['if'], 'always()')
                self.assertEqual(jobs['summary']['name'], 'Summary')
                self.assertEqual(jobs['consumers']['needs'], ['resolve', 'build'])
                self.assertTrue(any('ci_artifacts.py consumers' in step.get('run', '') for step in jobs['consumers']['steps']))
                if path.name.endswith('core.yml'):
                    publish = jobs.get('publish', jobs.get('release'))
                    self.assertIn('consumers', publish['needs'])
                    self.assertIn("needs.consumers.result == 'success'", publish['if'])
                self.assertEqual(jobs['build']['permissions'], {'contents': 'read'})

    def test_linux_only_scope_allows_skipped_apple_stages_only(self):
        spec = importlib.util.spec_from_file_location('ci_artifacts_stage_test', ROOT / 'scripts/ci_artifacts.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'Package.swift').write_text('// fixture\n')
            summary_path = root / 'summary.md'
            with patch.object(module, 'ROOT', root), patch.object(
                module.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', 'offline')
            ):
                base_env = {
                    'GITHUB_STEP_SUMMARY': str(summary_path),
                    'GITHUB_REPOSITORY': 'owner/repo',
                    'GITHUB_RUN_ID': '1',
                }
                with patch.dict(os.environ, {
                    **base_env,
                    'CI_NEEDS': json.dumps({
                        'verify': {'result': 'success'},
                        'resolve': {'result': 'success', 'outputs': {'validation_scope': 'linux-only'}},
                        'build': {'result': 'skipped'},
                        'consumers': {'result': 'skipped'},
                    }),
                }):
                    module.summary()
                self.assertIn('linux-only', summary_path.read_text())
                with patch.dict(os.environ, {
                    **base_env,
                    'CI_NEEDS': json.dumps({
                        'verify': {'result': 'success'},
                        'resolve': {'result': 'success', 'outputs': {'validation_scope': 'linux-only'}},
                        'build': {'result': 'failure'},
                        'consumers': {'result': 'skipped'},
                    }),
                }):
                    with self.assertRaises(SystemExit):
                        module.summary()
                with patch.dict(os.environ, {
                    **base_env,
                    'CI_NEEDS': json.dumps({
                        'verify': {'result': 'success'},
                        'resolve': {'result': 'success', 'outputs': {'validation_scope': 'linux-only'}},
                        'build': {'result': 'skipped'},
                        'consumers': {'result': 'skipped'},
                        'publish': {'result': 'skipped'},
                    }),
                }):
                    with self.assertRaises(SystemExit):
                        module.summary()

    def test_classify_scope_disables_rename_detection(self):
        spec = importlib.util.spec_from_file_location('ci_artifacts_rename_test', ROOT / 'scripts/ci_artifacts.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        captured = {}

        def fake_run(cmd, **_kwargs):
            captured['cmd'] = cmd
            return subprocess.CompletedProcess(cmd, 0, 'tests/test_ci_stages.py\ndocs/test_ci_stages.py\n', '')

        with patch.dict(os.environ, {'GITHUB_OUTPUT': ''}), patch.object(module.subprocess, 'run', side_effect=fake_run):
            result = module.classify_scope('pull_request', 'a' * 40, 'b' * 40)
        self.assertIn('--no-renames', captured['cmd'])
        self.assertEqual(result['validation_scope'], 'full')
