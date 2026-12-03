"""Lifecycle of the API owned by the desktop launcher."""
import os
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from core.local_server import local_api


class LocalServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {'TASKFLOW_API_URL': 'http://127.0.0.1:8787'}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_remote_api_does_not_spawn_or_probe(self):
        os.environ['TASKFLOW_API_URL'] = 'https://api.example.com'
        with patch('core.local_server.api_ready') as ready, patch('core.local_server.subprocess.Popen') as spawn:
            with local_api(self.root):
                pass
            ready.assert_not_called()
            spawn.assert_not_called()

    def test_existing_api_is_reused_without_process(self):
        with patch('core.local_server.api_ready', return_value=True), patch('core.local_server.subprocess.Popen') as spawn:
            with local_api(self.root):
                pass
            spawn.assert_not_called()

    def test_owned_api_waits_and_stops_even_when_ui_fails(self):
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_server.api_ready', side_effect=[False, False, True]), patch('core.local_server.subprocess.Popen', return_value=process) as spawn, patch('core.local_server.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'ui failed'):
                with local_api(self.root):
                    raise ValueError('ui failed')
            self.assertEqual(spawn.call_args.args[0][-2:], ['-m', 'server.app'])
            self.assertEqual(spawn.call_args.kwargs['env']['PORT'], '8787')
            process.terminate.assert_called_once()
            process.wait.assert_called_once()

    def test_crashed_api_never_opens_ui(self):
        process = Mock()
        process.poll.return_value = 1
        with patch('core.local_server.api_ready', return_value=False), patch('core.local_server.subprocess.Popen', return_value=process):
            with self.assertRaisesRegex(RuntimeError, 'api-startup.log'):
                with local_api(self.root):
                    self.fail('Must not open UI before API is ready')
            process.terminate.assert_not_called()

    def test_missing_url_defaults_to_local(self):
        os.environ.pop('TASKFLOW_API_URL')
        with patch('core.local_server.api_ready', return_value=True):
            with local_api(self.root):
                self.assertEqual(os.environ['TASKFLOW_API_URL'], 'http://127.0.0.1:8787')
                self.assertEqual(os.environ['TASKFLOW_ALLOW_LOCAL_API'], '1')

    def test_timeout_stops_owned_api(self):
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_server.api_ready', return_value=False), patch('core.local_server.subprocess.Popen', return_value=process):
            with self.assertRaisesRegex(RuntimeError, 'api-startup.log'):
                with local_api(self.root, timeout=0):
                    self.fail('Must not open UI on timeout')
            process.terminate.assert_called_once()

    def test_stuck_process_is_killed_after_termination_timeout(self):
        process = Mock()
        process.poll.return_value = None
        process.wait.side_effect = [subprocess.TimeoutExpired('api', 5), None]
        with patch('core.local_server.api_ready', return_value=False), patch('core.local_server.subprocess.Popen', return_value=process):
            with self.assertRaises(RuntimeError):
                with local_api(self.root, timeout=0):
                    pass
        process.kill.assert_called_once()
        self.assertEqual(process.wait.call_count, 2)

    def test_server_env_is_loaded_only_into_child(self):
        (self.root / 'server').mkdir()
        (self.root / 'server' / '.env').write_text('GOOGLE_CLIENT_SECRET=test-only-secret\nPORT=1234\n')
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_server.api_ready', side_effect=[False, True]), patch('core.local_server.subprocess.Popen', return_value=process) as spawn:
            with local_api(self.root):
                self.assertNotIn('GOOGLE_CLIENT_SECRET', os.environ)
                self.assertEqual(spawn.call_args.kwargs['env']['GOOGLE_CLIENT_SECRET'], 'test-only-secret')
                self.assertEqual(spawn.call_args.kwargs['env']['PORT'], '8787')

    def test_local_url_with_path_is_rejected(self):
        os.environ['TASKFLOW_API_URL'] = 'http://127.0.0.1:8787/wrong'
        with self.assertRaises(RuntimeError):
            with local_api(self.root):
                self.fail('Invalid API URL must not open UI')

    def test_explicit_runtime_config_wins_over_server_dotenv(self):
        (self.root / 'server').mkdir()
        (self.root / 'server' / '.env').write_text('TASKFLOW_SERVER_DB=old.sqlite\n')
        os.environ['TASKFLOW_SERVER_DB'] = 'runtime.sqlite'
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_server.api_ready', side_effect=[False, True]), patch('core.local_server.subprocess.Popen', return_value=process) as spawn:
            with local_api(self.root):
                self.assertEqual(spawn.call_args.kwargs['env']['TASKFLOW_SERVER_DB'], 'runtime.sqlite')
