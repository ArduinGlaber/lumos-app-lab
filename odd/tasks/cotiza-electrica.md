# cotiza-electrica

Objective: app «Cotiza Eléctrica» para José (cotización de trabajos
eléctricos desde el móvil, sin conexión), extendiendo la fábrica con un
adaptador reutilizable de cotización Flutter. Local, sin push/PR/merge.

## Specs
S1. Catálogo de actividades por categorías editables; categoría inicial
    «Instalación eléctrica para hogares» con las 36 actividades/precios USD
    del Excel de José (hoja Precios). Acceptance: contrato semilla con 36
    actividades; app permite crear categorías/actividades y editar precios.
S2. Cotización: cliente, fecha, proyecto/dirección; mano de obra por
    habitaciones (líneas actividad/precio editable/cantidad), subtotal por
    habitación. Acceptance: totales calculados en app y tests Dart.
S3. Suministradores con catálogo de productos por categorías, editable a
    mano y por CSV (categoria,producto,unidad,precio,moneda,notas);
    import actualiza por nombre+categoría, líneas malas señaladas sin
    romper el resto; export CSV. Acceptance: tests Dart de import/export.
S4. Al añadir material: opciones por suministrador y precio; materiales
    separados de mano de obra; subtotales, impuesto %, total general.
S5. Informe oficial PDF compartible: negocio/cliente/fecha/proyecto, mano
    de obra por habitaciones, materiales, subtotales, impuesto, total,
    notas/condiciones; suministrador ocultable. Acceptance: PDF generado
    en app (bytes %PDF) y compartido con share sheet.
S6. Flutter Android primero, identidad 6A (nombre/icono), persistencia
    local, sin conexión. Adaptador reutilizable `flutter-quote` en el
    registro; contrato con `quote_model` (semilla genérica, no eléctrica
    hardcodeada en el generador).

## Tasks
- [x] T1 Contrato quote_model + adaptador flutter-quote + resolución + tests
- [x] T2 Generador Dart (catálogos, cotización, CSV, PDF, share) + ejemplo
- [x] T3 Verificación: lab tests, ruff, flutter analyze/test, build web

## Log
- 2026-12-30: José aprobó implementar tras cerrar diseño en conversación.
- Verificación local: 141 tests lab OK, ruff OK, flutter analyze sin issues, flutter test 4/4 (widget, CSV, totales, PDF), build web release OK con título Cotiza Eléctrica. APK/emulador pendientes de Actions.
