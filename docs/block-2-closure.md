# Bloque 2 — Cierre de validación Android y seguridad

**Estado:** CERRADO CON UNA EXCEPCIÓN DE ENTORNO DOCUMENTADA  
**Fecha:** 2026-12-25  
**Rama de evidencia:** `security/loopback-memu-verification`  
**Commit validado:** `ccd4b8b308b600a79580c3c5a26161e1ad569c5e`

## Resultado ejecutivo

El Bloque 2 queda cerrado en compilación, seguridad del canal local, interacción Android, persistencia y aceptación en el dispositivo físico de referencia. GitHub Actions [Android #51834463118](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118) terminó correctamente en sus tres trabajos. La validación [contratos/generador #51834463124](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463124) también terminó correctamente en sus tres trabajos.

El usuario instaló el APK ARM64 en su Xiaomi Redmi 10 y confirmó: **«Instalé y todo perfecto»**.

El cierre no implica integración: [PR #71](https://github.com/ArduinGlaber/lumos-app-lab/pull/71) continúa abierto y sin fusionar. No se modificó `main`.

## Evidencia reproducible

- Commit: `ccd4b8b308b600a79580c3c5a26161e1ad569c5e`.
- Instrumentación Android: 10/10 pruebas aprobadas.
- Persistencia externa: `createPersistentNoteBeforeExternalForceStop` 1/1; UID `10211`; `adb force-stop` y relanzamiento sin reinstalar; `noteSurvivesExternalForceStopAndFreshProcess` 1/1.
- Cobertura adicional: recreación Activity, pulsaciones UIAutomator reales, CRUD autenticado WebView, selector nativo, cámara del sistema y adjuntos privados con eliminación.
- [Reporte de instrumentación](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17868285480).
- [APK ARM64 ligero](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17867637025).
- [Hello Lumos independiente](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17867694082).

Los tres trabajos Android fueron exitosos: Field Notes reference app, Hello Lumos independiente y notificación. La regresión de contratos/generador #51834463124 también pasó sus tres trabajos.

## Seguridad verificada

- Servidor enlazado exclusivamente a `127.0.0.1:8765`.
- Token aleatorio de sesión de 256 bits generado mediante `SecureRandom`.
- Rutas `/api/*` protegidas con Bearer token.
- Comparación constante mediante `hmac.compare_digest`.
- HTTP 401 ante token ausente o incorrecto.
- Token debug sólo en almacenamiento privado; no se persiste en release.
- Escaneo heurístico de secretos en archivos tracked ejecutado en CI.

El escáner es heurístico: no certifica ausencia total de secretos ni examina todo el historial Git.

## Entregable Android ligero

- Archivo: `lumos-field-notes-arm64-v8a-debug.apk`.
- ABI: `arm64-v8a` exclusivamente.
- Tamaño APK: 24.138.700 bytes (aprox. 23,0 MiB).
- SHA-256: `5cae5ebe1aaf057b49db040f14acd389d02e1454825b5a994940cf9c2351340d`.
- Artifact comprimido GitHub: 13.936.980 bytes.

La variante x86_64 se reserva para CI/emulador; no se incluye en la descarga destinada al Redmi 10. Se mantiene la regla permanente: todo entregable debe tener el menor tamaño viable sin sacrificar integridad, instalación, funcionalidad ni verificabilidad.

## Excepción documentada: MEmu

MEmu no fue ejecutado desde la sesión de ingeniería: no se dispuso de una instancia ni de su ADB. **No se afirma que MEmu haya pasado.** La CI/emulación Android fue exitosa y el usuario confirmó la validación física en el Redmi 10.

La aceptación de este bloque se cierra con esa limitación explícita. MEmu queda como verificación adicional si se requiere en una futura matriz de dispositivos; no se debe inferir su resultado a partir de CI ni del Redmi.

## Lecciones de errores del Bloque 2

Los errores superados quedan registrados en `lab/knowledge/lessons.json` y `docs/learning-log.md`:

- **CL-035:** recuperar ANR/recrear Activity antes de preparar el formulario.
- **CL-036:** cálculo CSS→pantalla anterior supersedido por CL-039.
- **CL-037:** mantener un único selector ABI compatible con Chaquopy.
- **CL-038:** compilar APK separados por ABI y publicar sólo ARM64 al usuario.
- **CL-039:** convertir coordenadas con el ancho real del WebView y `window.innerWidth`, validando límites físicos.
- **CL-040:** alinear el harness force-stop con la ruta del APK x86_64; no reinstalar entre preparación y recuperación.

Las lecciones CL-001 a CL-034 permanecen conservadas como historial de errores anteriores y reglas reutilizables. No se borran diagnósticos ni se reescribe la historia.

## Estado de integración

- PR #71: abierto, no fusionado.
- `main`: sin cambios por este cierre.
- Ningún merge ni release queda autorizado por este documento.
- Bloque 2: cerrado con la excepción MEmu descrita.
- Bloque 3: separado; no se inicia por este cierre.

## Criterio de cierre

CI Android, suite de instrumentación, seguridad, persistencia tras force-stop, starter independiente y validación física informada por el usuario tienen evidencia positiva. Las limitaciones y MEmu no ejecutado quedan expresamente visibles y no se presentan como resultados aprobados.
