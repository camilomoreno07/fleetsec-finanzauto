## ADDED Requirements

### Requirement: Pruebas de integración obligatorias
El workflow MUST ejecutar Pytest con PostgreSQL en paralelo a Gitleaks y exigir el éxito de ambos para aprobar Security Gate.

#### Scenario: Flujo legítimo
- **WHEN** los dos controles terminan con éxito
- **THEN** Security Gate aprueba la ejecución

#### Scenario: Intento de omitir un control
- **WHEN** un control falla, se cancela o se omite
- **THEN** Security Gate no aprueba la ejecución
