# FleetSec — Seguridad de una plataforma de telemetría

FleetSec permite consultar vehículos, gestionar conductores e importar telemetría. La API usa FastAPI y PostgreSQL y se ejecuta en local con datos ficticios. Para comprobar el aislamiento entre empresas, consulta las [pruebas de regresión](docs/evidence/remediations/README.md). Para revisar cómo se decide si un cambio puede integrarse, empieza por el [simulacro de doble aprobación](docs/break-glass.md#simulacro-del-30-de-diciembre-de-2026).

[Arranque local](#arranque-local) · [Resultados](#cómo-interpretar-los-resultados) · [Reporte de IA](#reporte-de-ia) · [Desafíos y próximos pasos](#desafíos-y-próximos-pasos)

## Guía de evaluación

| Punto | Qué revisar | Evidencia |
| --- | --- | --- |
| 01 · DevSecOps | Cómo se decide si un cambio pasa y qué ocurre en una emergencia | [Workflow](.github/workflows/devsecops.yml) · [Tiempos](docs/devsecops.md) · [DAST](docs/security/dast.md) · [Simulacro](docs/break-glass.md) |
| 02 · API segura | Qué comportamiento protege cada una de las diez remediaciones | [Contrato OpenAPI](app/openapi.yaml) · [Pruebas de regresión](docs/evidence/remediations/README.md) |
| 03 · AWS | Qué controles se evaluaron y qué brechas persisten | [Módulo y validación](infrastructure/README.md) · [Matriz de cumplimiento](#entregable-03-cumplimiento-de-aws) |
| 04 · Incidente | Qué señales investigar y qué decisiones tomar durante las primeras dos horas | [Indicadores](detection/threat-intelligence/README.md) · [Sigma](detection/sigma/README.md) · [Respuesta](incident-response/README.md) · [Resumen ejecutivo](incident-response/executive-summary/CEO.pdf) |

## Arranque local

Necesitas Docker en ejecución, Docker Compose v2, Make, OpenSSL y curl con soporte para `--retry-all-errors`. Comprueba que el puerto local 8000 esté libre. Desde la raíz del repositorio, inicia la API y PostgreSQL.

```bash
make secure
curl --retry 15 --retry-delay 2 --retry-all-errors -fsS http://127.0.0.1:8000/health
```

Durante el arranque, curl puede mostrar un error transitorio y volver a intentarlo. La respuesta final esperada es `{"status":"ok"}`. El [endpoint de salud](app/main.py) consulta PostgreSQL antes de responder. Si la API tarda en iniciar, consulta el estado de los servicios con `docker compose --env-file .env.secure -f compose.secure.yml ps`.

El [Makefile](Makefile) genera las claves locales en `.env.secure`. Mantén ese archivo fuera de Git y de las capturas. [Compose](compose.secure.yml) publica la API en el puerto 8000 de la interfaz local.

```bash
make test
make down-secure
```

Las pruebas usan una base temporal aislada. El segundo comando detiene la demostración y conserva el volumen de datos.

## Cómo interpretar los resultados

- La [ejecución #75](https://github.com/camilomoreno07/fleetsec-finanzauto/actions/runs/52780268885) completó los nueve trabajos en 4 minutos y 10 segundos. ZAP cubrió 13 de las 14 operaciones del contrato (92,9 %) con un JWT, sin hallazgos HIGH. Abrió tres Issues MEDIUM sobre la página de documentación: [#37](https://github.com/camilomoreno07/fleetsec-finanzauto/issues/37), [#38](https://github.com/camilomoreno07/fleetsec-finanzauto/issues/38) y [#39](https://github.com/camilomoreno07/fleetsec-finanzauto/issues/39).
- El [simulacro](docs/break-glass.md) documenta los rechazos con cero y una aprobación, la aceptación con dos y el cierre del ejercicio. El gate valida las aprobaciones automáticamente. Quien hace el merge debe comprobar el resultado vigente.
- El [registro de regresión](docs/evidence/remediations/README.md) documenta 281 pruebas aprobadas en `e754683`. Las 273 de seguridad ya están incluidas. El informe VAPT sigue pendiente de publicación.
- La matriz AWS reúne 18 controles PASS, 5 FAIL y 3 N/A. Terraform se validó en local con AWS Emulator.
- El punto 04 es un ejercicio de mesa con una cronología simulada. El [playbook](incident-response/playbooks/containment.md) describe las acciones propuestas.

## Reporte de IA

Usé Codex y Claude Code para preparar cambios, redactar pruebas y revisar documentación. Contrasté los resultados con las pruebas y los controles de integración. Dos correcciones muestran por qué fue necesaria esa revisión.

| Herramienta | Problema detectado | Corrección y comprobación |
| --- | --- | --- |
| Codex | El validador de imagen aceptó un inventario vacío en una prueba negativa. | Se exigió una lista no vacía de paquetes del sistema operativo y se repitió el [caso de prueba](scripts/test_trivy_image.py). |
| Claude Code | La primera expresión de filtrado de correos tardó 13 segundos ante una entrada de 60 000 caracteres. | Se limitaron las repeticiones y se añadió una [prueba de tiempo](app/tests/security/test_v08_pii_logging.py). |

## Desafíos y próximos pasos

1. Ampliar el DAST a la consulta de proveedores externos, la única operación sin cubrir, y repetirlo con cuentas de distintos roles.
2. Publicar el informe VAPT y el video de sustentación. Mantener diferenciadas las pruebas de regresión y las evidencias del informe.
3. Ampliar AWS Config a las regiones pendientes, registrar los accesos al bucket de CloudTrail y validar en una cuenta autorizada los controles que dependen de su estado. La validación local no acredita un despliegue.

## Entregable 03: cumplimiento de AWS

El módulo se validó con Terraform y con un plan contra AWS Emulator, un emulador local. **No se desplegó en una cuenta real.** Por eso los estados significan:

- **PASS:** el control está en el plan o lo comprueba una prueba. No acredita su funcionamiento en AWS.
- **FAIL:** el módulo no cumple el control completo. La columna de evidencia dice qué falta.
- **N/A:** no se puede evaluar sin una cuenta real o el recurso no existe en el módulo.

La numeración CIS es la de AWS Foundations v1.4.0. La relación con ISO/IEC 27001:2022 (Anexo A) y la Ley 1581 de 2012 es una interpretación propia, no una certificación.

| # | Control | CIS v1.4 | ISO 27001:2022 | Ley 1581 | Estado | Evidencia o brecha |
|---|---|---|---|---|---|---|
| 1 | Root sin claves de acceso | 1.4 | A.8.2 | Art. 4(g) | N/A | Terraform no puede eliminarlas. La regla `iam-root-access-key-check` las detecta en la cuenta. |
| 2 | MFA en root | 1.5 | A.8.5 | Art. 4(g) | N/A | Se activa en la cuenta. La regla `root-account-mfa-enabled` lo vigila. |
| 3 | Contraseñas de 14 caracteres | 1.8 | A.5.17 | Art. 4(g) | PASS | Prueba `data_protection`. También caducan a los 90 días. |
| 4 | Sin reutilizar las últimas 24 | 1.9 | A.5.17 | Art. 4(g) | PASS | Prueba `data_protection`. |
| 5 | Roles sin privilegios totales | 1.16 | A.5.15, A.8.2 | Art. 4(f) | PASS | El rol de ECS solo lee su secreto y lo descifra: `identity.tf`. |
| 6 | S3 cifrado con CMK | 2.1.1 | A.8.24 | Art. 4(g), 17(d) | PASS | SSE-KMS en los cuatro buckets: `storage.tf`. |
| 7 | S3 sin acceso público | 2.1.5 | A.8.3 | Art. 4(f), 4(h) | PASS | Pruebas `data_protection` y `secure_defaults`. |
| 8 | Volúmenes EBS cifrados | 2.2.1 | A.8.24 | Art. 17(d) | N/A | El módulo no crea volúmenes. La regla `encrypted-volumes` los vigila. |
| 9 | RDS cifrado con CMK | 2.3.1 | A.8.24 | Art. 4(g), 17(d) | PASS | Prueba `data_protection`. |
| 10 | CloudTrail en todas las regiones | 3.1 | A.8.15 | Art. 17(d) | PASS | `is_multi_region_trail`: `audit.tf`. |
| 11 | Integridad de los logs de CloudTrail | 3.2 | A.8.15 | Art. 17(d) | PASS | Validación de archivos y Object Lock en modo COMPLIANCE. |
| 12 | CloudTrail integrado con CloudWatch | 3.4 | A.8.15, A.8.16 | Art. 17(d) | PASS | `audit.tf`. |
| 13 | AWS Config en todas las regiones | 3.5 | A.8.9 | Art. 17(d) | FAIL | Solo se graba la región principal. |
| 14 | Registro de accesos al bucket de CloudTrail | 3.6 | A.8.15 | Art. 17(d) | FAIL | No está configurado (Checkov `CKV_AWS_18`). |
| 15 | CloudTrail cifrado con CMK | 3.7 | A.8.24 | Art. 17(d) | PASS | `audit.tf`. |
| 16 | Rotación anual de las CMK | 3.8 | A.8.24 | Art. 4(g) | PASS | Pruebas `data_protection` y `alert_delivery`. |
| 17 | VPC Flow Logs | 3.9 | A.8.16, A.8.20 | Art. 17(d) | PASS | Destinos S3 y CloudWatch: `audit.tf`. |
| 18 | Alarma por uso de root | 4.3 | A.8.16 | Art. 17(n) | FAIL | Detecta el login en consola, que es lo que pide el enunciado. CIS pide cualquier uso de root. |
| 19 | Alarma por cambios de IAM | 4.4 | A.8.16 | Art. 17(n) | PASS | `audit.tf`. |
| 20 | Alarma al deshabilitar o borrar una CMK | 4.7 | A.8.16, A.8.24 | Art. 17(n) | FAIL | Detecta `DisableKeyRotation`, que es lo que pide el enunciado. Faltan `DisableKey` y `ScheduleKeyDeletion`. |
| 21 | Alarma por cambios de security groups | 4.10 | A.8.16, A.8.20 | Art. 17(n) | PASS | `audit.tf`. |
| 22 | NACL sin puertos administrativos abiertos | 5.1 | A.8.20, A.8.22 | Art. 4(f) | FAIL | La capa de datos solo admite PostgreSQL. Las capas pública y de aplicación usan la NACL predeterminada. |
| 23 | Security groups sin SSH ni RDP abiertos | 5.2 | A.8.20 | Art. 4(f) | PASS | 16 de 16 comprobaciones de Checkov. |
| 24 | Security group predeterminado cerrado | 5.3 | A.8.20 | Art. 4(f) | PASS | `network.tf`. |
| 25 | TLS obligatorio en PostgreSQL | — | A.8.24 | Art. 4(g) | PASS | `rds.force_ssl=1`: `storage.tf`. |
| 26 | Copias de RDS durante 7 días y Multi-AZ | — | A.8.13, A.8.14 | Art. 17(d) | PASS | Prueba `data_protection`. |

Las decisiones, los fallos de Checkov y los límites de la validación están en [`infrastructure/README.md`](infrastructure/README.md).
