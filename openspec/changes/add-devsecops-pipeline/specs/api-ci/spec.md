## ADDED Requirements

### Requirement: Pruebas de integración obligatorias
El workflow MUST ejecutar Pytest con PostgreSQL en paralelo a Gitleaks y exigir el éxito de ambos para aprobar Security Gate.

#### Scenario: Flujo legítimo
- **WHEN** los dos controles terminan con éxito
- **THEN** Security Gate aprueba la ejecución

#### Scenario: Intento de omitir un control
- **WHEN** un control falla, se cancela o se omite
- **THEN** Security Gate no aprueba la ejecución

### Requirement: Políticas de código de FleetSec
El pipeline MUST probar las reglas locales, analizar los módulos de la API y exigir el resultado de Semgrep en Security Gate.

#### Scenario: Flujo legítimo
- **WHEN** la API cumple las reglas y los otros trabajos tienen éxito
- **THEN** el gate aprueba y se conserva el reporte JSON

#### Scenario: Incumplimiento de políticas
- **WHEN** se importa directamente el laboratorio, se usa `print` en la API o el análisis falla
- **THEN** el gate rechaza la ejecución
