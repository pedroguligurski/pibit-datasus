import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import config
from conversor import DataConversor


class DataPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.mount = Path(self.temp_dir.name)
        self.data_root = self.mount / "DATASUS"
        self.data_root.mkdir()
        self.environment = patch.dict(
            os.environ,
            {
                "DATASUS_MOUNT": str(self.mount),
                "DATASUS_ROOT": str(self.data_root),
            },
        )
        self.environment.start()
        self.mount_check = patch("config.os.path.ismount", return_value=True)
        self.mount_check.start()
        self.addCleanup(self.mount_check.stop)
        self.addCleanup(self.environment.stop)
        self.addCleanup(self.temp_dir.cleanup)

    def test_existing_csv_can_generate_missing_parquet_and_be_queried(self):
        converter = DataConversor()
        raw_file = self.data_root / "raw" / "SIM" / "PR" / "DOPR2022.dbc"
        raw_file.parent.mkdir(parents=True)
        raw_file.write_bytes(b"fixture")

        csv_file = self.data_root / "processed" / "SIM" / "PR" / "DOPR2022.csv"
        csv_file.parent.mkdir(parents=True)
        pd.DataFrame({"CID": ["I21", "C50"], "TOTAL": [4, 2]}).to_csv(
            csv_file, index=False
        )
        parquet_file = csv_file.with_suffix(".parquet")

        with patch.object(converter.dbc, "decompressFile") as decompress:
            with contextlib.redirect_stdout(io.StringIO()):
                result = converter.convert_files(
                    [os.path.join("SIM", "PR", "DOPR2022.dbc")]
                )

        decompress.assert_not_called()
        self.assertEqual(result, [str(csv_file)])
        self.assertTrue(parquet_file.is_file())
        sample = converter.consultar_parquet(str(parquet_file))
        self.assertEqual(sample["TOTAL"].tolist(), [4, 2])

    def test_cleaning_writes_curated_outputs_without_changing_processed_csv(self):
        converter = DataConversor()
        converter.remover_nulos = True
        csv_file = self.data_root / "processed" / "SIM" / "PR" / "DOPR2022.csv"
        csv_file.parent.mkdir(parents=True)
        pd.DataFrame({"CID": ["I21", None], "TOTAL": [4, None]}).to_csv(
            csv_file, index=False
        )
        original_content = csv_file.read_bytes()

        with patch.object(converter, "_perguntar_remover_nulos"):
            with contextlib.redirect_stdout(io.StringIO()):
                converter.limpar_arquivos(
                    [os.path.join("SIM", "PR", "DOPR2022.csv")]
                )

        curated_csv = (
            self.data_root / "curated" / "SIM" / "PR" / "DOPR2022.csv"
        )
        curated_parquet = curated_csv.with_suffix(".parquet")
        self.assertEqual(csv_file.read_bytes(), original_content)
        self.assertTrue(curated_csv.is_file())
        self.assertTrue(curated_parquet.is_file())
        self.assertEqual(len(pd.read_parquet(curated_parquet)), 1)

    def test_unmounted_nas_does_not_create_data_directories(self):
        with patch("config.os.path.ismount", return_value=False):
            with self.assertRaises(RuntimeError):
                config.layer_path("raw", "SIM", "PR", create=True)

        self.assertFalse((self.data_root / "raw").exists())

    def test_conversor_initializes_with_windows_default_paths(self):
        windows_root = str(self.data_root)
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("config.os.name", "nt"),
            patch("config.DEFAULT_NAS_MOUNT", str(self.mount)),
            patch("config.DEFAULT_DATASUS_ROOT", windows_root),
        ):
            converter = DataConversor()

        self.assertEqual(converter.DATA_ROOT, windows_root)


if __name__ == "__main__":
    unittest.main()
