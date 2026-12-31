# ADR 0002: PostgreSQL en la API y en RDS

- Estado: aceptada
- Fecha: 2026-12-26, implementada desde el [PR #5](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/5)

## Contexto

La API necesita una base relacional. Para RDS, el enunciado exige `ssl=1` y `log_connections=1` en el parameter group. `log_connections` es un parámetro de PostgreSQL.

## Decisión

Usar PostgreSQL en la API, en las pruebas y como motor de RDS en Terraform.

## Alternativas

- **MySQL.** Sirve para la API, pero no tiene `log_connections`. Habría que sustituir ese control y justificarlo.
- **SQLite para las pruebas.** Es más rápido, pero no reproduce el mismo comportamiento SQL. Una prueba en verde no diría lo mismo sobre la base real.

## Consecuencias

- Las [pruebas](../../Makefile) usan una base PostgreSQL temporal, separada de la base de la demostración.
- En RDS se configura `rds.force_ssl=1`, porque `ssl` habilita TLS pero no impide conexiones sin cifrar. El detalle está en la [documentación de infraestructura](../../infrastructure/README.md#tls-en-postgresql).
- **Diferencia por resolver:** el entorno local usa PostgreSQL 17 y el módulo de Terraform define la versión 16. Conviene igualarlas antes de desplegar.
