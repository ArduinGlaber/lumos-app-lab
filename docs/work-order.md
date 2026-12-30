# Orden de trabajo JSON: generar sin asistente conectado

La orden de trabajo es un contrato JSON (`lab/PROJECT_SPEC.schema.json`) que
describe una aplicación. Puede redactarla cualquier asistente en su web —sin
acceso a GitHub—, el propio usuario, o un asistente conectado. Una vez en
GitHub, **GitHub Actions la valida, genera la app Android, compila el APK y
sube la evidencia sin que ningún asistente esté presente**.

Salvedad honesta: Actions ejecuta recetas deterministas, no entiende lenguaje
natural ni inventa lógica nueva. La orden solo produce lo que las familias de
generadores actuales saben hacer (ver `docs/factory-capability-status.md`).
Lo que la fábrica no sepa hacer debe declararse en `brief.open_questions`,
no disfrazarse de requisito.

## Cómo se entrega la orden (desde el móvil)

Dos vías equivalentes:

1. **Issue form** «Orden de trabajo»: pega el JSON en el campo indicado y
   crea el issue. Solo los issues del propietario/colaboradores disparan la
   fábrica; el resto se ignora.
2. **Workflow dispatch**: Actions → «Factory work order» → Run workflow →
   pega el JSON en `work_order_json`.

El resultado queda en el run: APK arm64, orden recibida, plan normalizado,
fuente generada y `SHA256SUMS.txt` como artefacto `lumos-work-order-<id>`,
con resumen en texto ligero para conexiones malas.

## Instrucciones para el asistente que redacte la orden

Copia y pega este prompt en la web de cualquier asistente, sustituyendo la
descripción:

```text
Convierte la descripción siguiente en UNA orden de trabajo JSON para Lumos
App Lab. Devuelve SOLO el JSON, sin texto antes ni después, en un bloque
```json.

Reglas:
- schema_version: 1.
- project.id: kebab-case corto. project.name: nombre visible.
- brief.user_goal: el objetivo en una o dos frases. brief.mode: "create".
- brief.assumptions: cada suposición que hagas, explícita.
- brief.open_questions: todo lo que no sepas o que la fábrica no pueda
  generar hoy. No inventes capacidades.
- target: {"platform":"android","application_type":"mobile",
  "stack":"python-webview","frontend":"html-css-js","backend":"python",
  "min_android_api":30} salvo que la descripción pida otra cosa soportada.
- requirements: lista con id (MAYÚSCULAS-CON-GUIONES), description
  verificable, kind (functional|security|ux|data) y priority (P0|P1|P2).
  Un requisito por comportamiento observable, sin mezclar varios.
- acceptance: criterios given/when/then que se puedan probar en emulador.
- privacy: {"data_classification":"personal",
  "real_data_allowed_in_ci":false,"secrets_required":false} salvo que la
  descripción exija otra cosa; nunca incluyas secretos ni datos reales.
- Si la app guarda datos estructurados, añade data_model.entities con
  campos tipados (string|text|integer|number|boolean|date).
- design (opcional pero recomendado): display_name, tagline, style
  (material|minimal|bold), palette {seed,primary,background} en #rrggbb,
  color_mode (light|dark|system), density, navigation e icon
  {motif: initials|diamond|circle|bars, initials, foreground, background}.
  Si falta, la fábrica deriva una identidad determinista del proyecto:
  ninguna app sale ya sin icono ni paleta.
- Nada de código dentro del JSON: la orden describe, la fábrica genera.

Descripción: <pega aquí la descripción de la aplicación>
```

## Ejemplo mínimo válido

Ver `lab/examples/hello-lumos.project.json`. Validación local o en CI:

```bash
python3 lab/engine/validate_project.py orden.json --plan-out plan.json
```

Si la validación rechaza la orden, el error dice el campo exacto; corrige el
JSON y vuelve a entregarla. La fábrica nunca «arregla» una orden en silencio.
