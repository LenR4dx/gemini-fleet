"""Identity-bound attachment routing and trusted upload destination checks."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from gemini_fleet import account_upload, js_snippets


class IdentityUploadTests(unittest.TestCase):
    def test_chunked_upload_uses_bound_identity_and_never_caches(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.txt"
            path.write_bytes(b"a" * 65537)
            target = [{"targetId": "t", "identity": "key"}]
            replies = [{"ok": True, "identityIndex": 1},
                       {"ok": True, "sessionUrl": "https://push.clients6.google.com/upload/?authuser=1&upload_id=x", "identityIndex": 1},
                       {"ok": True}, {"ok": True, "blobId": "blob"}]
            with mock.patch.object(account_upload, "scoped_eval", side_effect=replies) as call:
                result = account_upload.identity_upload_attachment("key", path, targets=target, chunk_bytes=65536)
            self.assertEqual(result["blob"]["blobId"], "blob")
            self.assertEqual(call.call_count, 4)
            self.assertTrue(all(c.args[0] == "key" and c.kwargs["targets"] is target for c in call.call_args_list))
            self.assertIn("fleetAccountIndex !== 1", call.call_args_list[2].args[1])
            self.assertIn("offset:65536", call.call_args_list[3].args[1])
            self.assertIn(base64.b64encode(b"a").decode(), call.call_args_list[3].args[1])

    def test_unconfirmed_chunk_is_not_retried(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.txt"
            path.write_text("sample")
            replies = [{"ok": True, "identityIndex": 1}, {"ok": True, "sessionUrl": "https://push.clients6.google.com/upload/", "identityIndex": 1}, {"ok": False}]
            with mock.patch.object(account_upload, "scoped_eval", side_effect=replies) as call:
                with self.assertRaisesRegex(RuntimeError, "attachment_chunk_unconfirmed"):
                    account_upload.identity_upload_attachment("key", path)
            self.assertEqual(call.call_count, 3)

    def test_changed_account_index_prevents_upload_chunks(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.txt"
            path.write_text("sample")
            replies = [{"ok": True, "identityIndex": 1}, {"ok": True, "sessionUrl": "https://push.clients6.google.com/upload/", "identityIndex": 2}]
            with mock.patch.object(account_upload, "scoped_eval", side_effect=replies) as call:
                with self.assertRaisesRegex(RuntimeError, "attachment_start_unconfirmed"):
                    account_upload.identity_upload_attachment("key", path)
            self.assertEqual(call.call_count, 2)

    def test_url_validation_rejects_untrusted_origins_and_account_aliases(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        program = r'''
const code=process.env.SNIPPET;
const validate=new Function('location','window',code+'; return validateScottyUrl;')({origin:'https://gemini.google.com',pathname:'/u/1/app'},{});
const urls=[
 ['https://push.clients6.google.com/upload/?authuser=1',1,true],
 ['https://push.clients6.google.com/upload/?authuser=2',1,false],
 ['https://push.clients6.google.com/upload/?authuser=1&authuser=2',1,false],
 ['https://push.clients6.google.com.evil.test/upload/',1,false],
 ['https://user@push.clients6.google.com/upload/',1,false],
 ['https://push.clients6.google.com:444/upload/',1,false],
 ['https://push.clients6.google.com/other',1,false],
 ['http://push.clients6.google.com/upload/',1,false],
];
for(const [url,acct,want] of urls){let ok=true;try{validate(url,acct)}catch(_){ok=false}if(ok!==want)process.exit(1)}
'''
        subprocess.run(["node", "-e", program], env={**os.environ, "SNIPPET": js_snippets.SCOTTY_UPLOAD_HELPER_JS},
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
