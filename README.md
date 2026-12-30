# FleetSec — Finanzauto

Prueba técnica de Ingeniero de Ciberseguridad: pipeline DevSecOps, VAPT, hardening de AWS con Terraform y respuesta a incidentes.

| Entregable | Dónde está |
|---|---|
| 01. Pipeline DevSecOps | [`.github/workflows/`](.github/workflows/) y [`docs/security/`](docs/security/) |
| 02. Remediación | [`docs/evidence/remediations/`](docs/evidence/remediations/README.md) |
| 03. Hardening de AWS | [`infrastructure/`](infrastructure/README.md) y la tabla de esta página |
| 04. Detección y respuesta | [`detection/sigma/`](detection/sigma/README.md), [`detection/threat-intelligence/`](detection/threat-intelligence/README.md) e [`incident-response/`](incident-response/README.md) |

## Levantar la API segura

Requiere Docker con Docker Compose y `make`.

```bash
make secure
```

La API queda en `http://127.0.0.1:8000`. `make test` ejecuta las pruebas con una base temporal.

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
