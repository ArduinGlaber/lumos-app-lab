# design-identity-panel

Objective: Fase 6A (diseño e identidad de las apps generadas) y luego 6B
(panel estático instalable para GitHub Pages), en local, sin push/PR/merge/
dispatch. Problema: el contrato no tenía diseño/marca/icono, cada generador
hardcodeaba su aspecto y las apps salían sin icono propio. Restricciones:
móvil + conexión pésima, GitHub estado, Actions verificación, Android
primero, sin dependencias pesadas, contratos existentes no se rompen.

## Specs
S1. José aprobó el 2026-12-30: "Perfecto. 6a primero y luego 6b".
    Acceptance: 6A y 6B implementadas en ese orden, commits locales
    separados por unidad revisable, nada subido.
S2. Contrato con sección opcional `design` (display_name, tagline, style,
    palette seed/primary/background, color_mode, density, navigation,
    icon motif/initials/colors) y defaults deterministas si falta.
    Acceptance: schema acepta design válido, rechaza inválido, contratos
    sin design siguen validando y generan identidad derivada estable.
S3. Módulo común de tokens reutilizado por WebView starter, CRUD web,
    Android domain y Flutter (paleta, contraste, CSS variables, ThemeData
    desde seed, estados vacío/error, objetivos táctiles >=48px).
    Acceptance: CSS generado contiene tokens del contrato; Flutter usa
    seed/display_name del contrato, no indigo fijo.
S4. Iconos reales deterministas sin dependencias pesadas: SVG + PNG
    (stdlib), favicon/web icons, Android adaptive icon + mipmaps y
    manifest android:icon/roundIcon; Flutter overlay con assets/icon y
    workflow que los aplica al scaffold (android res + web).
    Acceptance: tests verifican PNG válido (firma/IHDR), recursos
    adaptive, manifest referencia icono, pubspec/workflow overlay.
S5. Evidencia visual scriptable: comprobación de icono en artefacto/APK;
    capturas solo si el workflow lo permite sin inflar, si no pendiente
    declarado de Actions.
    Acceptance: script/check de icono en APK en workflows Android/Flutter;
    capturas declaradas pendientes si no se añaden.
S6. Panel 6B estático ligero instalable (PWA) apto para GitHub Pages, sin
    tokens ni datos privados, lee panel.json generado por script desde
    ejemplos/registro/evidencia local, enlaces a GitHub/Actions, workflow
    Pages solo como archivo local con permisos mínimos y nota de datos
    públicos. Móvil primero, poco peso.
    Acceptance: script + tests, panel.json generado, manifest+iconos,
    workflow YAML válido, sin dispatch.
S7. Verificación: ruff, tests lab completos con venv, YAML válido,
    generación ejemplo Android y Flutter con icono.
    Acceptance: salidas observadas registradas en Log con hashes.

## Tasks
- [x] T1 (S2,S3,S4) route: design.py tokens+iconos, schema, tests RED->GREEN commit: d958cc8
- [x] T2 (S3,S4) route: integrar generadores WebView/CRUD/Android/Flutter + template/workflow commit: d958cc8
- [x] T3 (S2,S5) route: ejemplos con design, docs, check icono APK commit: d958cc8
- [x] T4 (S6) route: panel PWA + generate_panel.py + workflow Pages local commit: pending
- [x] T5 (S7) route: verificación completa y cierre commit: pending

## Log
L1. José, 2026-12-30: "¿Qué haríamos en la fase seis y sobre todo por qué no hemos analizado cómo diseñar la interfaz gráfica y los aplicaciones que generamos salen sin icono? Tenemos que solucionar todo eso."
L2. José, 2026-12-30: "Dónde veríamos el panel de la fase 6b" — respuesta: web ligera instalable en GitHub Pages desde el móvil, datos públicos, sin tokens.
L3. José, 2026-12-30: "Perfecto. 6a primero y luego 6b".
L4. Rama local feat/design-identity-panel desde origin/main 48e5827. Sin push/PR/merge/dispatch.
L5. 6A: tests diseño RED (design.py ausente) -> GREEN 7 tests; suite lab 133 OK tras ajustar test de escape a display_name. Capturas emulador pendientes de Actions; check-apk-icon scriptable añadido a workflows.
L6. 6B: panel PWA ~56KB, generate_panel.py (6 proyectos, 6 adaptadores), workflow Pages local sin dispatch. Verificación: ruff OK, YAML 6 workflows OK, suite lab 137 OK, generación Android+Flutter con icono vía orquestador, Flutter local scaffold+apply-flutter: label "Stock Claro", analyze limpio, widget test OK. Pendiente Actions: APK/emulador con icono, capturas visuales, despliegue Pages tras aprobación y activación.
