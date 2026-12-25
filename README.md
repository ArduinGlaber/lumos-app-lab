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

## Estado actual
El primer vertical slice valida contratos de proyecto y genera una aplicación local de notas con Python + HTML/CSS/JS. El adaptador Android usa Chaquopy y WebView. Es un prototipo acotado, no un generador universal. La compilación de APK ha funcionado; la prueba de emulador más reciente falló en el paso de smoke test y sigue pendiente de diagnóstico. No se considera validado para distribución.

## Estructura
- `lab/engine/`: validación de contratos y generación.
- `lab/PROJECT_SPEC.schema.json`: contrato JSON v1.
- `lab/examples/`: especificaciones de ejemplo.
- `lab/tests/`: pruebas del motor y del código generado.
- `lab/adapters/`: adaptadores de plataforma.
- `.github/workflows/`: CI y pruebas de Android.

## Ejecución local
Requiere Python 3.12 y `jsonschema`:

```bash
python -m pip install 'jsonschema>=4.23,<5'
python -m unittest discover -s lab/tests -v
python lab/engine/validate_project.py lab/examples/simple-field-notes.project.json
python lab/engine/generate_web_python.py lab/examples/simple-field-notes.project.json --out ./build/generated
```

## Seguridad
No subir datos reales, credenciales, claves de firma ni APK privados. El servidor loopback del prototipo Android todavía requiere endurecimiento antes de producción.

## Procedencia
Primera importación desde `ArduinGlaber/fichas-lumos`, rama `lab/natural-language-app-builder`. La importación conserva los archivos del laboratorio como snapshot; el historial Git original permanece en el repositorio de origen.

