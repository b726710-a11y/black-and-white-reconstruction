"""The offline release check must fail on an altered binary or result."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import verify_reader as verifier


class VerifyReaderTest(unittest.TestCase):
    def test_digest_mutation_and_swapped_profile(self):
        manifest=Path(__file__).resolve().parents[1]/"evidence"/verifier.EVIDENCE
        proof=json.loads(manifest.read_bytes())
        count=0
        for name in verifier.SUITES:
            observed=json.loads(json.dumps(verifier.expected_rows(proof,name)))
            count+=verifier.compare(proof,name,observed)
            if isinstance(observed,list):
                observed.reverse()
            else:
                observed["sha256"]="0"*64
            with self.assertRaises(ValueError):
                verifier.compare(proof,name,observed)
        self.assertEqual(count,proof["identical_checks"])

    def test_bad_reader_never_runs(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            digest=sha256(b"original").hexdigest()
            for binary in ("reader.exe","reader-linux"):
                (root/binary).write_bytes(b"changed")
            records=f"{digest}  reader.exe\n{digest}  reader-linux\n"
            with patch.object(verifier.subprocess,"run") as process:
                for platform in ("win32","linux"):
                    with patch.object(verifier.sys,"platform",platform):
                        for text,error in [(records,"checksum mismatch"),(records*2,"Duplicate")]:
                            (root/"SHA256SUMS").write_text(text,encoding="utf-8")
                            with self.assertRaisesRegex(ValueError,error):
                                verifier.verify(root)
                process.assert_not_called()
