## Why

El control de secretos ya funciona, pero los cambios de la API pueden romper el arranque sin que GitHub Actions lo detecte.

## What Changes

Ejecutar las pruebas de la API segura en cada PR hacia `main` y cada push a `main`.

## Capabilities

### New Capabilities

- `api-ci`: pruebas de integración con PostgreSQL y evaluación de resultados.

## Impact

El workflow de GitHub Actions reutiliza el Makefile de la API segura.

Semgrep comprueba la separación del laboratorio y el uso del registro de la aplicación en cada ejecución.
