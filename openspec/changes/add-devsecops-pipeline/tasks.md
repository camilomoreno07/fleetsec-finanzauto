# Tasks

## 1. Pruebas de la API segura

- [x] 1.1 Ejecutar `make test` con PostgreSQL en paralelo a Gitleaks y exigir ambos resultados en Security Gate. Verificar con la API en una copia limpia y comprobar que el gate rechaza fallos, omisiones y cancelaciones. Commit: `ci: integrate pytest with PostgreSQL`

## 2. Políticas de código

- [x] 2.1 Integrar Semgrep con dos reglas locales y exigir su resultado en Security Gate. Verificar con ejemplos permitidos y rechazados, un informe JSON y los estados del gate. Commit: `ci: enforce FleetSec code policies with Semgrep`
