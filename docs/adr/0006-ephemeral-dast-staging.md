# ADR 0006: Staging efímero para el DAST

- Estado: aceptada
- Fecha: 2026-12-30, implementada en el [PR #36](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/36)

## Contexto

El enunciado pide ejecutar ZAP con un JWT sobre un endpoint de staging. El proyecto no tiene un entorno desplegado y el pipeline completo debe terminar en 15 minutos o menos.

## Decisión

Levantar en cada ejecución la misma imagen `runtime` con una base nueva, dentro de una red de Docker y [sin puertos publicados](../../security/zap/compose.yml). ZAP la analiza y todo se destruye al terminar.

## Alternativas

- **Staging permanente.** Se parece más a producción, pero hay que pagarlo, protegerlo y limpiarlo. Además, dos análisis simultáneos compartirían datos.

## Consecuencias

- Cada análisis parte del mismo estado y no expone un entorno a Internet.
- No se prueban CloudFront, el WAF, el balanceador ni TLS, porque no forman parte de este staging.
- `GET /api/v1/integrations/fetch` queda sin cubrir, porque exige un proveedor externo autorizado. La cobertura es de 13 de 14 operaciones. Los demás límites están en la [guía de DAST](../security/dast.md#límites).
