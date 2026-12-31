import json
import tempfile
import unittest
from pathlib import Path

from lab.engine import generate_flutter_quote
from lab.engine.validate_project import load_adapter_registry, resolve_adapter, validate

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "lab/examples/quote-demo.project.json"


class FlutterQuoteGeneratorTest(unittest.TestCase):
    def test_quote_contract_resolves_to_quote_adapter(self):
        project = validate(EXAMPLE, ROOT / "lab/PROJECT_SPEC.schema.json")
        adapter = resolve_adapter(project, load_adapter_registry())
        self.assertEqual(adapter["id"], "flutter-quote")
        cats = project["quote_model"]["activity_categories"]
        self.assertEqual(cats[0]["name"], "General installation")
        self.assertEqual(len(cats[0]["activities"]), 3)

    def test_generation_emits_app_identity_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "app"
            report = generate_flutter_quote.generate(EXAMPLE, out)
            self.assertEqual(report["adapter_id"], "flutter-quote")
            main = (out / "lib/main.dart").read_text(encoding="utf-8")
            self.assertIn("Quote Demo", main)
            self.assertIn("parseSupplierCsv", main)
            self.assertIn("buildQuotePdf", main)
            self.assertIn("showSearchPicker", main)
            self.assertIn("whatsappTextUrl", main)
            self.assertIn("shareWhatsAppImage", main)
            self.assertIn("InvoicePage", main)
            self.assertTrue((out / "assets/icon/icon-512.png").exists())
            identity = json.loads((out / "identity.json").read_text(encoding="utf-8"))
            self.assertEqual(identity["display_name"], "Quote Demo")

    def test_contract_without_quote_model_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate_flutter_quote.generate(
                    ROOT / "lab/examples/inventory-catalog-flutter.project.json",
                    Path(tmp) / "app")


if __name__ == "__main__":
    unittest.main()
