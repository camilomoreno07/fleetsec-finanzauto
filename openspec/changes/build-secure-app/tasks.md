# Tasks

Cada tarea es un commit e incluye las pruebas de todos los escenarios que implementa. Verificación común de los grupos 2 y 3: pasan las pruebas de la tarea y, si hay un PoC asociado, termina en 1 contra la app segura.

## 1. Base

- [x] 1.1 Crear el esqueleto de `app/`: configuración, modelos, semilla, `/health`, errores genéricos, Dockerfile, servicio en Compose y base de pruebas. Verificar: `make test` pasa, el contenedor no corre como root y la app no arranca si falta una variable obligatoria. Commit: `feat(app): add secure fleet API skeleton`
- [ ] 1.2 Implementar `security-logging` (V-08). Va antes que los endpoints para que ninguno registre PII. Verificar: `pytest app/tests/security/test_v08_pii_logging.py`. Commit: `feat(logging): redact pii at every log level`

## 2. Identidad y permisos

- [ ] 2.1 Implementar login, `/users/me` y JWT estricto (V-02). Verificar: `test_v02_jwt.py` y PoC en 1. Commit: `feat(auth): enforce signed jwt with strict claims`
- [ ] 2.2 Implementar el límite de intentos (V-07). Verificar: `test_v07_rate_limit.py` y PoC en 1. Commit: `feat(auth): throttle failed login attempts`
- [ ] 2.3 Implementar la autorización central y `/drivers` (V-09). Verificar: `test_v09_idor.py` y PoC en 1. Commit: `feat(drivers): enforce object level authorization`
- [ ] 2.4 Implementar perfil y `/admin/users` (V-05). Verificar: `test_v05_mass_assignment.py` y PoC en 1. Commit: `feat(users): restrict editable profile fields`
- [ ] 2.5 Implementar la exportación con clave externa (V-10). Verificar: `test_v10_credentials.py` y PoC en 1. Commit: `feat(internal): load integration key from environment`

## 3. Entradas no confiables

- [ ] 3.1 Implementar vehículos y búsqueda (V-01). Verificar: `test_v01_sqli.py` y PoC en 1. Commit: `feat(vehicles): add parameterized plate search`
- [ ] 3.2 Implementar la descarga de documentos (V-06). Verificar: `test_v06_path_traversal.py` y PoC en 1. Commit: `feat(documents): confine downloads to authorized files`
- [ ] 3.3 Implementar la importación XML (V-04). Verificar: `test_v04_xxe.py` y PoC en 1. Commit: `feat(telemetry): reject dtd and entities in xml import`
- [ ] 3.4 Implementar la consulta a proveedores (V-03). Verificar: `test_v03_ssrf.py` y PoC en 1. Commit: `feat(integrations): restrict outbound requests to allowed hosts`

## 4. Integración

- [ ] 4.1 Exportar `app/openapi.yaml` y crear la prueba que detecta diferencias. Verificar: la prueba falla al cambiar un endpoint sin regenerar. Commit: `feat(app): publish openapi contract`
- [ ] 4.2 Guardar la evidencia contra la app segura. Verificar: `make poc-secure` muestra 10 de 10 rechazadas y `make test` pasa completo. Commit: `docs(vapt): add remediation evidence`
