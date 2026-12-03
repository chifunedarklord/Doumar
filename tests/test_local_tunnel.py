"""Desktop owns only the ngrok process it starts."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from core.local_tunnel import local_tunnel, matching_tunnel

PUBLIC = 'https://demo.ngrok-free.dev'
API = 'http://127.0.0.1:8787'


class TunnelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = patch.dict(os.environ, {'TASKFLOW_API_URL': API, 'TASKFLOW_PUBLIC_URL': PUBLIC}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        inspector = patch('core.local_tunnel.read_tunnels', return_value=None)
        inspector.start()
        self.addCleanup(inspector.stop)

    def test_remote_api_does_not_start_tunnel(self):
        os.environ['TASKFLOW_API_URL'] = 'https://api.example.com'
        with patch('core.local_tunnel.tunnel_ready') as ready, patch('core.local_tunnel.subprocess.Popen') as spawn:
            with local_tunnel(self.root):
                pass
            ready.assert_not_called()
            spawn.assert_not_called()

    def test_non_ngrok_public_url_is_not_managed(self):
        os.environ['TASKFLOW_PUBLIC_URL'] = 'https://api.example.com'
        with patch('core.local_tunnel.subprocess.Popen') as spawn:
            with local_tunnel(self.root):
                pass
            spawn.assert_not_called()

    def test_existing_correct_tunnel_is_reused(self):
        with patch('core.local_tunnel.tunnel_ready', return_value=True), patch('core.local_tunnel.subprocess.Popen') as spawn:
            with local_tunnel(self.root):
                pass
            spawn.assert_not_called()

    def test_owned_tunnel_starts_with_fixed_url_and_stops(self):
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_tunnel.tunnel_ready', side_effect=[False, False, True]), patch('core.local_tunnel.shutil.which', return_value='/bin/ngrok'), patch('core.local_tunnel.subprocess.Popen', return_value=process) as spawn, patch('core.local_tunnel.time.sleep'):
            with local_tunnel(self.root):
                pass
            args = spawn.call_args.args[0]
            self.assertIn('--url='+PUBLIC, args)
            self.assertIn(API, args)
            process.terminate.assert_called_once()

    def test_missing_binary_reports_actionable_error(self):
        with patch('core.local_tunnel.tunnel_ready', return_value=False), patch('core.local_tunnel.shutil.which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'ngrok'):
                with local_tunnel(self.root):
                    self.fail('UI must not open')

    def test_timeout_stops_owned_tunnel(self):
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_tunnel.tunnel_ready', return_value=False), patch('core.local_tunnel.shutil.which', return_value='/bin/ngrok'), patch('core.local_tunnel.subprocess.Popen', return_value=process):
            with self.assertRaisesRegex(RuntimeError, 'ngrok-startup.log'):
                with local_tunnel(self.root, timeout=0):
                    self.fail('UI must not open')
            process.terminate.assert_called_once()

    def test_match_requires_exact_public_url_and_local_upstream(self):
        tunnel = {'public_url':PUBLIC,'config':{'addr':'http://localhost:8787'}}
        self.assertTrue(matching_tunnel(tunnel,PUBLIC,API))
        self.assertFalse(matching_tunnel(tunnel,'https://other.ngrok-free.dev',API))
        self.assertFalse(matching_tunnel(tunnel,PUBLIC,'http://127.0.0.1:9999'))
        tunnel['config']['addr'] = 'http://remote.example:8787'
        self.assertFalse(matching_tunnel(tunnel,PUBLIC,API))

    def test_other_running_tunnel_is_not_changed_or_stopped(self):
        with patch('core.local_tunnel.tunnel_ready', return_value=False), patch('core.local_tunnel.read_tunnels', return_value=[{'public_url':'https://other.ngrok-free.dev'}]), patch('core.local_tunnel.subprocess.Popen') as spawn:
            with self.assertRaisesRegex(RuntimeError, 'không khớp'):
                with local_tunnel(self.root):
                    self.fail('Wrong tunnel must not open UI')
            spawn.assert_not_called()

    def test_owned_tunnel_stops_when_ui_raises(self):
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_tunnel.tunnel_ready', side_effect=[False, True]), patch('core.local_tunnel.read_tunnels', return_value=None), patch('core.local_tunnel.shutil.which', return_value='/bin/ngrok'), patch('core.local_tunnel.subprocess.Popen', return_value=process):
            with self.assertRaisesRegex(ValueError, 'UI'):
                with local_tunnel(self.root):
                    raise ValueError('UI')
            process.terminate.assert_called_once()

    def test_server_secrets_not_passed_to_ngrok(self):
        (self.root/'server').mkdir()
        (self.root/'server'/'.env').write_text('VNPAY_HASH_SECRET=private\nNGROK_AUTHTOKEN=test-token\n')
        process = Mock()
        process.poll.return_value = None
        with patch('core.local_tunnel.tunnel_ready', side_effect=[False, True]), patch('core.local_tunnel.read_tunnels', return_value=None), patch('core.local_tunnel.shutil.which', return_value='/bin/ngrok'), patch('core.local_tunnel.subprocess.Popen', return_value=process) as spawn:
            with local_tunnel(self.root):
                env = spawn.call_args.kwargs['env']
                self.assertNotIn('VNPAY_HASH_SECRET', env)
                self.assertEqual(env['NGROK_AUTHTOKEN'], 'test-token')
                self.assertNotIn('test-token', ' '.join(spawn.call_args.args[0]))
