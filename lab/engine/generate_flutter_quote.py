"""Generate a Flutter quote application from a contract quote_model.

Reusable generator family: activity categories with seed prices, suppliers
with CSV catalogs, room-by-room labor, materials compared across suppliers,
tax/totals and a shareable PDF report. The seed data comes from the
contract, so the same generator serves any trade. Android + Web overlay;
iOS/macOS pending (macOS runner + Apple signing), desktop unverified.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

try:
    from . import design as design_module
    from .validate_project import validate
except ImportError:  # pragma: no cover - CLI script path
    import design as design_module  # type: ignore[no-redef]
    from validate_project import validate  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
TEMPLATE = ROOT / "templates" / "flutter_quote_main.dart"
GENERATOR_VERSION = 1
FLUTTER_VERSION = "3.50.0"
SHARED_PREFERENCES_VERSION = "2.5.6"
MATERIAL_UI_VERSION = "1.14.0"
SHARE_PLUS_VERSION = "13.3.1"
URL_LAUNCHER_VERSION = "6.3.3"


def _dart_string(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$") + "'"


def _package_name(project_id: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", project_id.lower())


def _pubspec(project: dict[str, Any]) -> str:
    return f"""name: {_package_name(project['project']['id'])}
description: {json.dumps(project['project']['description'])}
publish_to: 'none'
version: 1.0.0+1

environment:
  sdk: '>=3.5.0 <4.0.0'
  flutter: '>=3.47.0'

dependencies:
  flutter:
    sdk: flutter
  shared_preferences: {SHARED_PREFERENCES_VERSION}
  material_ui: {MATERIAL_UI_VERSION}
  share_plus: {SHARE_PLUS_VERSION}
  url_launcher: {URL_LAUNCHER_VERSION}

dev_dependencies:
  flutter_test:
    sdk: flutter

flutter:
  uses-material-design: true
  assets:
    - assets/icon/
    - assets/brand/
"""


def _widget_test(project: dict[str, Any], tokens: dict[str, Any]) -> str:
    name = tokens["display_name"].replace("'", "\\'")
    category = project["quote_model"]["activity_categories"][0]["name"]
    return f"""import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:{_package_name(project['project']['id'])}/main.dart';

void main() {{
  testWidgets('quote app shows identity and seed category', (tester) async {{
    SharedPreferences.setMockInitialValues({{}});
    await tester.pumpWidget(const QuoteApp());
    await tester.pumpAndSettle();
    expect(find.text('{name}'), findsOneWidget);
    await tester.tap(find.text('Actividades'));
    await tester.pumpAndSettle();
    expect(find.textContaining('{category}'), findsOneWidget);
  }});

  test('csv import keeps good lines and flags bad ones', () {{
    final (products, errors) = parseSupplierCsv(
        'categoria,producto,unidad,precio,moneda,notas\\n'
        'Cables,Cable #12,ML,1.20,USD,\\n'
        'Rota,Sin precio,U,abc,USD,\\n'
        'Tomas,Toma doble 110V,U,2.50,USD,');
    expect(products.length, 2);
    expect(errors.length, 1);
    expect(errors.first, contains('Línea 3'));
  }});

  test('totals: rooms, materials, tax', () {{
    final q = <String, dynamic>{{
      'rooms': [
        {{'name': 'Portal', 'lines': [
          {{'name': 'Lámpara', 'unit': 'U', 'price': 5, 'qty': 2}},
        ]}},
      ],
      'materials': [
        {{'name': 'Cable', 'unit': 'ML', 'price': 1.2, 'qty': 10}},
      ],
      'tax_percent': 10,
    }};
    expect(laborTotal(q), 10);
    expect(materialsTotal(q), 12);
    expect(grandTotal(q), closeTo(24.2, 0.001));
  }});

  test('currency conversion USD/CUP at global rate', () {{
    expect(convert(9700, 'CUP', 'USD', 970), 10);
    expect(convert(10, 'USD', 'CUP', 970), 9700);
    final q = <String, dynamic>{{
      'rooms': [{{'name': 'R', 'lines': [
        {{'name': 'A', 'unit': 'U', 'price': 970, 'qty': 2, 'currency': 'CUP'}}]}}],
      'materials': [
        {{'name': 'M', 'unit': 'U', 'price': 5, 'qty': 2, 'currency': 'USD'}}],
      'tax_percent': 0,
    }};
    expect(grandTotal(q, 'USD', 970, 'USD'), 12);
    expect(grandTotal(q, 'CUP', 970, 'USD'), 11640);
  }});

  test('listed maps are live references (draft persistence)', () {{
    final state = <String, dynamic>{{'quotes': [
      <String, dynamic>{{'client': 'A', 'rooms': <dynamic>[]}}]}};
    final q = listOf(state['quotes']).first;
    q['rooms'] = [{{'name': 'Portal', 'lines': []}}];
    expect(listOf(state['quotes']).first['rooms'].length, 1);
  }});

  test('material CUP lowercase converts; supplier text clean', () {{
    final q = <String, dynamic>{{'rooms': [], 'tax_percent': 0, 'materials': [
      {{'name': 'Cable', 'unit': 'm', 'price': 9700, 'qty': 1,
        'currency': 'cup', 'supplier': 'Juan 555'}}]}};
    expect(materialsTotal(q, 'USD', 970, 'USD'), 10);
    expect(supplierOrderText(q, 'Juan 555'), contains('necesito tu ayuda'));
    expect(supplierOrderText(q, 'Juan 555'), isNot(contains('555,')));
  }});

  test('keyword search and whatsapp link', () {{
    expect(matchesQuery('Colocación de tomas 110V', 'toma'), isTrue);
    expect(matchesQuery('Canaleta recta', 'toma'), isFalse);
    expect(whatsappTextUrl('+53 5 123-4567', 'Hola mundo'),
        'https://api.whatsapp.com/send?phone=5351234567&text=Hola%20mundo');
  }});

  test('pdf report starts with %PDF', () {{
    final state = <String, dynamic>{{
      'business_name': 'Negocio', 'currency': 'USD',
    }};
    final q = <String, dynamic>{{
      'client': 'Cliente', 'date': '1/1/2027', 'project': 'Casa',
      'rooms': [], 'materials': [], 'tax_percent': 0, 'notes': 'Validez 15 días',
    }};
    final bytes = buildQuotePdf(state, q, showSupplier: false);
    expect(String.fromCharCodes(bytes.take(4)), '%PDF');
  }});
}}
"""


def generate(project_path: Path, output_dir: Path) -> dict[str, Any]:
    project = validate(project_path, SCHEMA)
    target = project["target"]
    if target.get("stack") != "flutter" or target["platform"] not in ("android", "web"):
        raise ValueError(
            "The Flutter quote generator supports stack='flutter' with "
            "platform android or web; iOS is pending (macOS runner + signing)."
        )
    if not project.get("quote_model"):
        raise ValueError("The Flutter quote generator requires a contract quote_model.")
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Output directory is not empty: {output_dir}")
    tokens = design_module.resolve_design(project)
    design_module.write_icon_assets(tokens, output_dir / "assets" / "icon")
    design_module.write_icon_assets(tokens, output_dir / "web" / "icons")
    (output_dir / "web" / "favicon.png").write_bytes(
        (output_dir / "web" / "icons" / "favicon.png").read_bytes())
    (output_dir / "web" / "manifest.json").write_text(
        design_module.web_manifest(tokens), encoding="utf-8")
    design_module.write_android_icon_resources(tokens, output_dir / "android" / "res")
    design_module.write_identity(tokens, output_dir)
    (output_dir / "assets" / "brand").mkdir(parents=True, exist_ok=True)
    # A declared asset directory must contain a real asset or the
    # release build fails; seed it with the generated icon until the
    # client app drops in its own brand logo/seal.
    (output_dir / "assets" / "brand" / "logo.png").write_bytes(
        (output_dir / "assets" / "icon" / "icon-512.png").read_bytes())
    (output_dir / "lib").mkdir(parents=True, exist_ok=True)
    (output_dir / "test").mkdir(parents=True, exist_ok=True)
    (output_dir / "pubspec.yaml").write_text(_pubspec(project), encoding="utf-8")
    (output_dir / "analysis_options.yaml").write_text(
        "analyzer:\n  language:\n    strict-casts: true\n", encoding="utf-8")
    seed = json.dumps(project["quote_model"], ensure_ascii=False)
    main_dart = TEMPLATE.read_text(encoding="utf-8")
    main_dart = main_dart.replace(
        "'__APP_NAME__'", _dart_string(tokens["display_name"]))
    main_dart = main_dart.replace("'__SEED_JSON__'", _dart_string(seed))
    main_dart = main_dart.replace(
        "__SEED__", tokens["palette"]["seed"].lstrip("#").upper())
    (output_dir / "lib" / "main.dart").write_text(main_dart, encoding="utf-8")
    (output_dir / "test" / "widget_test.dart").write_text(
        _widget_test(project, tokens), encoding="utf-8")
    (output_dir / "project.json").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output_dir / "README.md").write_text(
        "# Generated Flutter quote application\n\n"
        "Offline quotes: activity categories, suppliers with CSV catalogs, "
        "room labor, materials, tax/totals, PDF report via share sheet.\n"
        f"Flutter {FLUTTER_VERSION}; scaffold android+web, overlay, "
        "`flutter analyze`, `flutter test`, `flutter build apk --release`.\n"
        "iOS/macOS pending (macOS runner + Apple signing); desktop unverified.\n",
        encoding="utf-8")
    report = {
        "report_version": 1,
        "status": "flutter_quote_application_generated",
        "generator": "generate_flutter_quote.py",
        "generator_version": GENERATOR_VERSION,
        "project_id": project["project"]["id"],
        "adapter_id": "flutter-quote",
        "flutter_version": FLUTTER_VERSION,
        "platforms": ["android", "web"],
        "activity_categories": [
            {"name": c["name"], "activities": len(c["activities"])}
            for c in project["quote_model"]["activity_categories"]
        ],
        "design": tokens,
        "generated_files": sorted(
            str(p.relative_to(output_dir))
            for p in output_dir.rglob("*") if p.is_file()),
        "implemented_capabilities": [
            "editable activity categories with contract seed prices",
            "suppliers with product categories, manual edit and CSV import/export",
            "room-by-room labor with subtotals; materials compared by supplier/price",
            "tax percent and grand total; local persistence, offline",
            "official PDF/photo invoice via share sheet, supplier hideable",
            "keyword search in activity/material catalogs",
            "WhatsApp wa.me supplier orders and client message",
            "agreed dark interface and brand logo/seal in documents",
            "contract design tokens, icon assets and adaptive Android icon",
        ],
        "not_implemented": [
            "iOS/macOS builds (macOS runner + Apple signing)",
            "desktop builds (unverified)",
            "CSV file picker (import by paste, export via share sheet)",
            "production release signing configuration",
        ],
    }
    (output_dir / "generation-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.project, args.out), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
