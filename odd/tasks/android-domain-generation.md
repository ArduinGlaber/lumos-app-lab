# android-domain-generation

Objective: Phase 3 (local first, upload later at José's direction) — generate a real Android domain application from a contract data_model, instead of only a starter scaffold.
Problem: the domain-neutral CRUD generator targets web only and its server/UI assume no loopback authentication; the Android starter has auth and packaging but no domain logic. An inventory-style contract cannot become an Android app today.
Why: Android end-to-end is the factory priority; José operates from a mobile phone and Actions is the build engine, so the generated source must compose with the existing WebView template and loopback host.
Scope: new python-webview-domain adapter reusing the CRUD engine, token-aware generated UI, registry/resolution/SPI integration, an Android inventory example contract, tests proving authenticated CRUD over the loopback host locally.
Constraints: everything stays local until José approves upload; no fake capabilities — relationships/workflows beyond entity CRUD remain declared not implemented; emulator/APK evidence remains an Actions layer after upload.

## Specs
S1. "Hagamos primero todo el work en local y luego subimos"
    Acceptance: Phase 3 is implemented and verified locally on a stacked branch; nothing is pushed.
S2. An Android contract with data_model generates a domain app, not a starter.
    Acceptance: adapter resolution prefers the domain adapter when a data_model is present; generated server exposes entity CRUD behind the per-Activity token; generated UI sends the token.
S3. Honest boundaries.
    Acceptance: generation report lists not-implemented items; contracts without data_model keep resolving to the starter.

## Tasks
- [x] T1 (S2) route: domain generator commit: pending
- [x] T2 (S2-S3) route: registry/resolution/SPI commit: pending
- [x] T3 (S1-S3) route: example, tests, verification commit: pending

## Log
L1. "Hagamos primero todo el work en local y luego subimos"
L2. Classification: substantial — new adapter, resolution semantics and auth composition.
L3. Verification (local, 2026-12-29): orchestrator on the Android inventory example resolves python-webview-domain and generates; authenticated CRUD proven over the loopback host (401 without token, 201 create, search, health); ruff clean; lab tests 120 OK. Nothing pushed, per José's local-first direction.
