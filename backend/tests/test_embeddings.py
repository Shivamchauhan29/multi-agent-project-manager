"""Exercise cache checks and local encoding without downloading weights."""
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend import check_embeddings as embeddings


class OfflineTests(unittest.TestCase):
    def test_missing_cache_and_local_recovery_without_provider(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / embeddings.REVISION
            output = Path(directory) / "fixture.sql"
            settings = {"BGE_CACHE_DIR": directory, "BGE_REVISION": embeddings.REVISION}
            encoder = Mock()
            a = [1] + [0] * 1023
            b = [0, 1] + [0] * 1022
            encoder.return_value.encode.return_value = [a, b, a]
            with (
                patch.dict(os.environ, settings, clear=True),
                patch.dict(sys.modules, {"sentence_transformers": Mock(SentenceTransformer=encoder)}),
                patch.object(embeddings, "OUTPUT", output),
                patch("builtins.print"),
            ):
                with self.assertRaisesRegex(SystemExit, "Model files missing"):
                    embeddings.main()
                encoder.assert_not_called()
                self.assertFalse(output.exists())
                for name in ("config.json", "modules.json", "tokenizer.json",
                             "1_Pooling/config.json", "pytorch_model.bin"):
                    path = folder / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                embeddings.main()
                encoder.assert_called_once_with(str(folder), device="cpu", local_files_only=True,
                                                trust_remote_code=False)
                self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
                self.assertIn("on commit drop", output.read_text())
