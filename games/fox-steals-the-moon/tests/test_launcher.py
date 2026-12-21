import errno
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import Mock, patch

from app import Server
from foxmoon.provider import Director
import launch_game as launcher

class DummySite(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.end_headers()
        self.wfile.write(b"<html><title>Not the fox game</title></html>")
    def log_message(self, *args): pass

class Launch(unittest.TestCase):
    def test_missing_config_forces_offline_and_drops_inherited_key(self):
        with TemporaryDirectory() as root:
            e=launcher.game_environment(Path(root),{"MOON_MODE":"live","MOON_API_KEY":"not-a-real-key","Path":"sample"})
        self.assertEqual(e,{"Path":"sample","MOON_MODE":"offline"})

    def test_config_is_data_with_bom_quotes_and_literal_value(self):
        with TemporaryDirectory() as root:
            p=Path(root)/"model.local.env"
            p.write_text('MOON_MODE=live\nMOON_MODEL="example-model" # test\nMOON_API_KEY=mock=never-expanded%#\nPATH=ignored\n',encoding="utf-8-sig")
            e=launcher.game_environment(Path(root),{"Path":"sample"})
        self.assertEqual(e,{"Path":"sample","MOON_MODE":"live","MOON_MODEL":"example-model","MOON_API_KEY":"mock=never-expanded%#"})

    def test_invalid_setting_does_not_print_value(self):
        with TemporaryDirectory() as root:
            p=Path(root)/"model.local.env"
            p.write_text('MOON_API_KEY="dummy-not-a-secret\n',encoding="utf-8")
            with self.assertRaises(ValueError) as err:
                launcher.game_environment(Path(root),{})
            self.assertNotIn("dummy",str(err.exception))

    def test_no_browser_or_process_when_unrelated_port_is_running(self):
        with patch.object(launcher,"listener",return_value="other"), patch.object(launcher,"open_game") as op, patch.object(launcher.subprocess,"Popen") as start, patch.object(launcher,"report"):
            self.assertEqual(launcher.main(),1)
        op.assert_not_called()
        start.assert_not_called()

    def test_matching_process_is_reused_without_reading_config(self):
        with patch.object(launcher,"listener",return_value="game"), patch.object(launcher,"open_game") as op, patch.object(launcher,"game_environment") as env, patch.object(launcher.subprocess,"Popen") as start:
            self.assertEqual(launcher.main(),0)
        op.assert_called_once_with()
        env.assert_not_called()
        start.assert_not_called()

    def test_browser_opens_after_verified_start(self):
        process=Mock()
        process.poll.side_effect=[None,None,0]
        process.wait.return_value=0
        with patch.object(launcher,"listener",side_effect=["free","free","game"]), patch.object(launcher,"game_environment",return_value={"MOON_MODE":"offline"}), patch.object(launcher.subprocess,"Popen",return_value=process) as start, patch.object(launcher,"open_game") as op, patch.object(launcher,"report"):
            self.assertEqual(launcher.main(),0)
        self.assertEqual(start.call_args.args[0][-2:],["--port","8781"])
        self.assertEqual(start.call_args.kwargs["env"],{"MOON_MODE":"offline"})
        self.assertEqual(start.call_args.kwargs["cwd"],launcher.ROOT)
        op.assert_called_once_with()

    def test_real_loopback_recognizes_both_game_and_unrelated_page(self):
        for server,expect in [(Server(0,Director({})),"game"),(ThreadingHTTPServer(("127.0.0.1",0),DummySite),"other")]:
            t=Thread(target=server.serve_forever,daemon=True)
            t.start()
            try:
                with patch.object(launcher,"PORT",server.server_port): self.assertEqual(launcher.listener(),expect)
            finally:
                server.shutdown()
                server.server_close()
                t.join(timeout=2)

    def test_refusal_is_free(self):
        with patch.object(launcher.http.client.HTTPConnection,"connect",side_effect=ConnectionRefusedError(errno.ECONNREFUSED,"mock")):
            self.assertEqual(launcher.listener(),"free")
