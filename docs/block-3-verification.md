# Bloque 3 — Verificación de capacidades genéricas de fábrica

**Rama de trabajo:** `feat/block-3-factory-verification`  
**Base:** `main` en `c4ed9976d221d66f7bf80df951a8a14cf65836c3`  
**Estado de integración:** propuesta aislada; no se modifica `main`, PR #30 ni el cierre de PR #71.

## 1. Creación desde lenguaje natural

### Contrato conversacional verificado

La capa de comprensión de lenguaje natural es ChatGPT, según la arquitectura rectora. No hay un modelo NLP ni un proveedor de IA embebido en el repositorio. ChatGPT consolida el brief, aclara decisiones materiales, genera un contrato JSON revisable y espera aprobación antes de invocar la acción de creación.

Brief usado para la prueba reproducible:

> Build an inventory catalog to add, search, update and remove products, track quantities and prices, and mark products active/inactive.

Contrato de prueba versionado en el laboratorio: `lab/examples/inventory-catalog-web.project.json`.

### Ejecución y comprobaciones

- `python3 lab/engine/validate_project.py lab/examples/inventory-catalog-web.project.json --plan-out /tmp/lumos-block3-plan.json`
- `python3 lab/engine/generate_data_web.py lab/examples/inventory-catalog-web.project.json --out /tmp/lumos-block3-inventory`
- Suite de CI: `python -m unittest discover -s lab/tests -v`.

La prueba `test_natural_language_inventory_brief_generates_a_working_domain_neutral_app` comprueba que el contrato de inventario selecciona `python-web-crud`, produce `server.py`, HTML/CSS/JS y `generation-report.json`, y ejecuta create → search → update → delete con persistencia SQLite.

La prueba existente `test_creates_a_domain_neutral_web_crud_application` verifica además la ruta de creación/registro, adapter ID y reporte de generación. `test_generated_http_server_serves_ui_and_real_crud_requests` comprueba la UI estática y CRUD por HTTP real.

### Límite exacto

No es generación universal desde texto libre sin intervención conversacional: ChatGPT realiza la interpretación y aprobación; el motor consume un contrato validado. El generador web implementa entidades/campos tipados y CRUD/search/SQLite. No genera por sí solo reglas de negocio complejas, relaciones, flujos multiusuario, autenticación, TLS, despliegue ni política de migración/backup. La ruta Android Python/WebView es un starter scaffold, no un generador de workflows Android de dominio. Kotlin/Compose permanece en estado no integrado/pendiente en el registro actual; no se alteró PR #30.

## 2. Modificación de una aplicación existente

### Cambio funcional ejercitado

La prueba `test_existing_generated_app_receives_a_reviewed_functional_patch_without_regression`:
1. Genera un inventario desde el contrato de ejemplo.
2. Inicializa un repositorio Git local y captura el commit base.
3. Crea un worktree aislado `lumos/block3-inventory-summary`.
4. Aplica un unified diff revisado a `server.py` mediante `git_patch_executor.execute_patch`.
5. Añade el endpoint funcional `GET /api/summary`, que devuelve número de productos y unidades en stock.
6. Verifica el endpoint nuevo y vuelve a probar create/read/update/delete existentes.
7. Confirma que el repositorio original sigue en `main`, limpio y en el mismo commit; el parche queda sin commit ni push.

La modificación probada añade una capacidad concreta sin reemplazar ni romper el CRUD anterior.

### Comando de verificación

`python -m unittest discover -s lab/tests -p 'test_factory_block3_e2e.py' -v`

La suite general de contratos/generador también se ejecuta para comprobar no regresión.

### Límite exacto

El executor local necesita un clone existente y un unified diff revisado. No inventa el parche, no ejecuta código no confiable del proyecto, no hace commit ni push y no publica un PR. Las operaciones remotas GitHub son realizadas por ChatGPT mediante la conexión autorizada y deben validarse por separado con las Actions propias del repositorio cliente. Este bloque prueba modificación local aislada sobre una aplicación previamente generada; no afirma una publicación remota de cliente.

## 3. Inspección y recuperación parcial de APK

### Artefacto real

Se descargó el artifact ARM64 de GitHub Actions [run #51834463118](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118), artifact [17867637025](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17867637025).

- APK: `lumos-field-notes-arm64-v8a-debug.apk`
- Tamaño: 24.138.700 bytes.
- SHA-256: `5cae5ebe1aaf057b49db040f14acd389d02e1454825b5a994940cf9c2351340d`.

### Comando ejecutado

`python3 lab/engine/apk_recovery.py <apk-extraido> --out <directorio-vacio> --jadx --apktool`

El CLI se ejecutó sobre el APK real con las fuentes exactas del inspector y su parser binario obtenidas de la rama de trabajo. El contenedor no pudo clonar GitHub por resolución DNS; el artefacto sí se obtuvo desde la integración GitHub y el código se leyó mediante la conexión autorizada. La salida completa del CLI se conservó en el entorno de ejecución; el resumen verificable se versiona en [block-3-apk-inspection.json](evidence/block-3-apk-inspection.json).

### Resultado de inspección

- Formato confirmado: APK Android ZIP; 131 entradas, 27.393.540 bytes expandidos.
- Manifest: binario XML, 6.356 bytes; paquete `org.lumos.generated`; minSdk 24; targetSdk 35.
- Permisos solicitados: `android.permission.INTERNET` y `org.lumos.generated.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`.
- Permiso propio declarado: `org.lumos.generated.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`.
- Flags de aplicación: `debuggable=true`, `allowBackup=false`, `usesCleartextTraffic=true`.
- Extracción: 108 archivos: 20 assets, 73 recursos empaquetados, 4 archivos DEX, 9 bibliotecas nativas, 1 manifest y 1 tabla `resources.arsc`.
- El parser binario nuevo extrae metadatos seleccionados del manifest y permisos; no reconstruye un AndroidManifest.xml completo.
- JADX: `NO DISPONIBLE`; Apktool: `NO DISPONIBLE`. No se decodificó el árbol de recursos ni se reconstruyó un proyecto.

**Conclusión obligatoria:** `original_source_recovered=false`; `buildable_project_reconstructed=false`. DEX es bytecode compilado; assets y recursos empaquetados no equivalen al código fuente original. El APK es una build debug, no un release de producción.

## 4. Familias y tecnologías soportadas

| Familia/stack | Estado demostrado | Límite |
|---|---|---|
| Python + HTML/CSS/JS + SQLite, web | Implementado: CRUD basado en entidades/campos, búsqueda, validación y persistencia | No cubre workflows complejos, auth multiusuario, relaciones, deployment ni producción |
| Python + Android WebView | Starter genérico y reference adapter con CI Android | No genera lógica de negocio Android arbitraria; requiere completar cada app y validar su build |
| Python/WebView específico de Field Notes | Adapter especializado, no fallback genérico | No usarlo para proyectos ajenos a notas |
| Kotlin/Compose | No integrado en esta rama; registry actual lo declara no implementado | No afirmar soporte ejecutable; PR #30 no fue tocado |
| Flutter, Kivy, BeeWare y otros | No demostrados por la matriz ejecutable actual | No prometer generación/build sin adapter implementado y CI |

Por tanto, Lumos App Lab **no se declara una fábrica universal**. Es una fábrica conversacional con un generador web genérico ejecutable, un starter Android WebView y herramientas acotadas para modificación e inspección de APK.

## 5. Lecciones y trazabilidad

No se añaden CL-041+: durante las pruebas de este bloque no se registró un fallo de producto reproducible que justificara una lección nueva. Al reconciliar el catálogo con el historial, se detectó que CL-024 existía en `docs/learning-log.md` pero faltaba en `lab/knowledge/lessons.json`; se restauró en el catálogo como `active`, respetando su estado histórico de validación pendiente. El catálogo queda con CL-001 a CL-040; CL-036 permanece `superseded` por CL-039. Las limitaciones de entorno (shell sin resolución DNS, JADX/Apktool ausentes) se reportan como límites de ejecución, no como defectos del laboratorio.

## 6. Estado de verificación

La validación de fábrica [GitHub Actions #51849713438](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849713438) terminó en **success** para el commit `39cb047aa85859ce99b30d48dfe23a1dcfeaf93b`. El job de contrato/generador ejecutó **104 pruebas de laboratorio, todas aprobadas**, incluyendo las dos pruebas nuevas de creación/modificación y las tres pruebas del parser binario de manifest. También terminó correctamente la regresión del generador especializado Field Notes y la notificación final. El workflow realizó además la validación de contrato, las pruebas del catálogo de lecciones y la comprobación de sintaxis JavaScript.

El workflow Android de referencia [#51849713451](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849713451) fue activado por el filtro de rutas del repositorio, pero seguía `pending` sin jobs disponibles al cerrar este registro. No forma parte de la aceptación del Bloque 3 y no se utiliza para reabrir ni revalidar el Bloque 2.

MEmu sigue **NO VERIFICADO** según el cierre del Bloque 2; este bloque no reabre ni modifica esa validación.
