import csv
import math
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from oer import Config, calculate, read_csv, run, target_point

HERE = Path(__file__).parent
CFG = Config(0.2, "SHE-offset", "uncorrected", 10, ph=1.0,
             ref_vs_she_V=0.2, ru_ohm=10, ir_fraction=0.5)


class OERTests(unittest.TestCase):
    def test_synthetic_interpolation(self):
        rows = calculate(read_csv(HERE/"sample.csv"), CFG)
        result = target_point(rows, 10, 1.23)
        self.assertEqual(result["status"], "interpolated")
        self.assertAlmostEqual(result["E_RHE_V_before_additional_ir"], 1.55916)
        self.assertAlmostEqual(result["E_RHE_V_after_additional_ir"], 1.54916)
        self.assertAlmostEqual(result["eta_mV_after_additional_ir"], 319.16)

    def test_exact_measurement(self):
        cfg = Config(1, "RHE", "uncorrected", 10)
        rows = calculate([(1.2, 0.005), (1.4, 0.01), (1.5, 0.015)], cfg)
        result = target_point(rows, 10, 1.23)
        self.assertEqual(result["status"], "measured")
        self.assertAlmostEqual(result["eta_mV_after_additional_ir"], 170)

    def test_signed_current_and_units(self):
        rows = calculate([(1.10, -0.002), (1.20, 0.002)], CFG)
        self.assertAlmostEqual(rows[0]["j_mA_cm2"], -10)
        self.assertAlmostEqual(rows[0]["additional_ir_drop_V"], -0.01)
        self.assertAlmostEqual(rows[1]["additional_ir_drop_V"], 0.01)

    def test_no_extrapolation(self):
        rows = calculate(read_csv(HERE/"sample.csv"), CFG)
        result = target_point(rows, 1000, 1.23)
        self.assertEqual(result["status"], "not_reached")
        self.assertIsNone(result["eta_mV_after_additional_ir"])

    def test_multiple_crossings(self):
        cfg = Config(1, "RHE", "uncorrected", 10)
        rows = calculate([(1.1, 0.005), (1.2, 0.015), (1.3, 0.005)], cfg)
        self.assertEqual(target_point(rows, 10, 1.23)["status"], "ambiguous")

    def test_plateau(self):
        cfg = Config(1, "RHE", "uncorrected", 10)
        rows = calculate([(1.1, 0.005), (1.2, 0.01), (1.3, 0.01)], cfg)
        self.assertEqual(target_point(rows, 10, 1.23)["status"], "ambiguous")

    def test_reject_double_compensation(self):
        with self.assertRaises(ValueError):
            replace(CFG, input_ir_state="already-corrected").validate()

    def test_validate_metadata(self):
        for cfg in [replace(CFG, area_cm2=0), replace(CFG, ru_ohm=-1),
                    replace(CFG, ir_fraction=1.1), replace(CFG, ph=None),
                    Config(1, "RHE", "uncorrected", 10, ph=1),
                    replace(CFG, target_mA_cm2=float("nan"))]:
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                cfg.validate()

    def test_validate_invalid_input(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/"bad.csv"
            for text in ["E,I\n1,0.2\n2,0.3\n", "potential_V,current_A\n1,0.1\n2,nan\n",
                         "potential_V,current_A\n1,0.1\n2,0.2,3\n"]:
                p.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_csv(p)

    def test_output_and_nonoverwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/"output"
            original = (HERE/"sample.csv").read_bytes()
            summary = run(HERE/"sample.csv", dest, CFG)
            self.assertEqual(summary["row_count"], 7)
            self.assertEqual(set(p.name for p in dest.iterdir()), {"processed.csv", "summary.json", "lsv.svg"})
            self.assertIn("<svg", (dest/"lsv.svg").read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                run(HERE/"sample.csv", dest, CFG)
            self.assertEqual(original, (HERE/"sample.csv").read_bytes())


if __name__ == "__main__":
    unittest.main()
