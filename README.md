# Lumos App Lab

Laboratorio autónomo para crear, modificar y recuperar aplicaciones desde descripciones en lenguaje natural, código fuente o APK.

## Objetivos, por prioridad
1. Crear aplicaciones desde una descripción general.
2. Modificar aplicaciones existentes desde repositorios y fuentes.
3. Inspeccionar y recuperar lo técnicamente recuperable desde APK, documentando siempre las pérdidas.

## Stack y principios
- Python como lenguaje principal por defecto.
- HTML, CSS y JavaScript para interfaces web mantenibles.
- Adaptadores especializados para Android y otras plataformas cuando aporten valor.
- ODD: Explore → resolver incertidumbres de producto → dimensionar → RED/GREEN/REFACTOR → verificar → registrar evidencias.
- Graphify forma parte de Explore para cambios estructurales cuando esté disponible; no se afirma su ejecución si no está disponible.
- Los artefactos deben ser trazables a commit, toolchain, dependencias, pruebas y SHA-256.
- Build, validación en emulador, aceptación en dispositivo físico, integración y publicación son puertas distintas.

## Mejora continua
Cada fallo en cualquier aplicación presente o futura se analiza como posible aprendizaje para el laboratorio: causa raíz, capa responsable, lección generalizable, corrección en la capa adecuada, regresión y evidencia de verificación. Consulta [Ciclo de aprendizaje continuo](docs/continuous-learning-loop.md).

## Estado actual verificado (2026-12-25; actualizado tras PR #71 y #72)
- La rama `main` contiene la base integrada de contratos, generación Python/SQLite, registro durable de proyectos, planes de modificación, inspección/recuperación de APK, aprendizaje continuo y handoff GitHub operado por ChatGPT.
- El adaptador Android WebView de referencia pasó la CI de extremo a extremo, incluidas cámara, selector nativo de fotografías, adjuntos, pulsaciones UIAutomator y persistencia tras `force-stop`/relanzamiento. Evidencia: [CI Android run 51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894). El usuario confirmó además la validación física en Xiaomi Redmi 10.
- Hello Lumos pasó su workflow independiente en esa misma corrida. Estos casos son validaciones, no límites del dominio del laboratorio.
- PR #68, PR #71 y PR #72 están integrados en `main`. PR #71: `542654b066c29d11b542f1effccc70674c6edd95`; PR #72: `d4226ca44ba417690b1a77453d10b1a93438ca19` (HEAD actual de `main`). PR #68 conserva su merge commit `b00b6ba48c7a5a10e446abc9b028b4bc4458f27b`.
- La rama `feat/kotlin-compose-starter` y PR #30 permanecen en borrador, separados de `main`; no forman parte del baseline validado.
- Las capacidades y límites precisos se mantienen en [estado de capacidades](docs/factory-capability-status.md). Las lecciones reutilizables están en `lab/knowledge/lessons.json` y su historial humano en `docs/learning-log.md`.

La interfaz propia del laboratorio se encuentra en `lab/ui/`; consulta `lab/ui/README.md` para distinguir las capacidades de interfaz disponibles de los flujos que todavía requieren integración adicional.

## Estructura
- `lab/ui/`: interfaz del producto Lumos App Lab y servidor local.
- `lab/engine/`: validación de contratos y generación.
- `lab/PROJECT_SPEC.schema.json`: contrato JSON v1.
- `lab/examples/`: especificaciones de ejemplo.
- `lab/tests/`: pruebas del motor, frontend generado y shell de la interfaz del laboratorio.
- `lab/adapters/`: adaptadores de plataforma.
- `.github/workflows/`: CI y pruebas de Android.

## Ejecución local
Requiere Python 3.12 y `jsonschema` para los tests y el generador:

```bash
python -m pip install 'jsonschema>=4.23,<5'
python -m unittest discover -s lab/tests -v
python lab/engine/validate_project.py lab/examples/simple-field-notes.project.json
python lab/engine/generate_web_python.py lab/examples/simple-field-notes.project.json --out ./build/generated
```

Para abrir la interfaz del laboratorio no se necesitan dependencias adicionales:

```bash
python3 lab/ui/serve.py
```

Después abre http://127.0.0.1:8766/.

## Seguridad
No subir datos reales, credenciales, claves de firma ni APK privados. El servidor loopback del prototipo Android todavía requiere endurecimiento antes de producción.

## Procedencia
Primera importación desde `ArduinGlaber/fichas-lumos`, rama `lab/natural-language-app-builder`. La importación conserva los archivos del laboratorio como snapshot; el historial Git original permanece en el repositorio de origen.


## Cierre de validación Android (2026-12-25)

El Bloque 2 quedó cerrado con excepción MEmu documentada. Android CI #51834463118 y contratos/generador #51834463124 pasaron; la instrumentación Android aprobó 10/10, incluida persistencia tras force-stop desde un orquestador externo. El usuario confirmó funcionamiento en Xiaomi Redmi 10. Consulta [cierre del Bloque 2](docs/block-2-closure.md) y [registro de aprendizaje](docs/learning-log.md). La integración posterior de PR #71 y PR #72 está registrada más abajo; ambos están fusionados en `main`.


## Factory capability verification

The current supported families and their verified boundaries are documented in [factory capability status](docs/factory-capability-status.md). The Block 3 execution record and APK evidence are in [docs/block-3-verification.md](docs/block-3-verification.md). La verificación del Bloque 3 fue integrada en `main` mediante PR #72 (merge commit `d4226ca44ba417690b1a77453d10b1a93438ca19`). Esta integración no implica soporte universal ni autoriza merges futuros.


## Integración final y trazabilidad (2026-12-25)

- PR #71 — seguridad loopback, escaneo de secretos, harness MEmu y empaquetado Android por ABI: **MERGED** en `main`, commit `542654b066c29d11b542f1effccc70674c6edd95`.
- PR #72 — verificación genérica de creación, modificación e inspección APK (Bloque 3): **MERGED** en `main`, commit `d4226ca44ba417690b1a77453d10b1a93438ca19`. Ese commit es el HEAD verificado de `main`.
- Android CI [run #51849837011](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849837011), intento 2: **SUCCESS**, con los tres trabajos aprobados (Field Notes reference, Hello Lumos independiente y notificación). El primer intento tuvo un fallo transitorio Binder/memoria del emulador; el reintento del job afectado terminó correctamente. No se crea una lección nueva sin una causa raíz reproducible.
- La suite de fábrica [run #51849713438](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849713438) aprobó 104 pruebas del laboratorio.
- MEmu continúa **NO VERIFICADO**. La CI Android y la validación física en Xiaomi Redmi 10 no se presentan como sustitutos de una ejecución real en MEmu.
- PR #30 permanece abierto en borrador y fuera de `main`; no fue modificado. No hay autorización general para merges futuros.
- El catálogo estructurado conserva CL-001 a CL-040. El registro humano ahora incluye también CL-016 a CL-018, que estaban en el JSON pero faltaban en `docs/learning-log.md`.
