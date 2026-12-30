# Análisis dinámico autenticado de la API

El trabajo `ZAP - DAST autenticado` levanta la imagen de ejecución de la API segura con una base nueva y la analiza con OWASP ZAP Automation Framework. No hay un staging permanente: este existe solo durante el escaneo, dentro de una red de Docker y sin puertos publicados. `make dast` ejecuta el mismo escaneo en local y deja los informes en `dast-report/`.

## Cómo funciona

1. `scripts/dast.sh` inicia sesión una vez con la cuenta ficticia de administrador y entrega el JWT a ZAP en una variable de entorno. El script falla si el token aparece en los resultados.
2. `security/zap/plan.yaml` importa el contrato que publica la API, envía datos ficticios válidos y ejecuta el escaneo pasivo y el activo.
3. `scripts/zap_gate.py` calcula la cobertura y evalúa las severidades.
4. `scripts/zap_issues.py` abre los Issues en un trabajo aparte, el único de este workflow con permiso para escribirlos.

## Política

| Resultado | Decisión |
|---|---|
| HIGH | Falla el trabajo y el Security Gate. ZAP no tiene nivel CRITICAL: High es su máximo. |
| MEDIUM | Abre un Issue con la etiqueta `security/medium`. No bloquea. |
| LOW o INFO | Queda en el informe. |
| Cobertura menor que 80 %, informe ausente o error de ZAP | Falla el trabajo. |

Cada regla de ZAP tiene un solo Issue abierto. Si el hallazgo reaparece después de cerrarlo, se abre otro.

## Cómo se mide la cobertura

Se cuentan operaciones del contrato (método y ruta). Una operación está cubierta si el log de la API registra al menos una respuesta 2xx a una petición de ZAP y, cuando exige JWT, si además reconoció al usuario. Importar la URL o recibir un 401 no cuenta.

## Límites

- `GET /api/v1/integrations/fetch` no queda cubierta: exige un proveedor HTTPS autorizado y el staging no tiene ninguno. ZAP la ataca, pero solo recibe rechazos.
- El límite de intentos sigue activo, así que casi todos los ataques al login reciben 429.
- Cada regla activa tiene un minuto como máximo. En la prueba local, la de XSS en el DOM llegó a ese límite y quedó incompleta, porque abre navegadores. Las demás terminaron en menos de 10 segundos.
- El escaneo usa un solo rol. La separación entre roles y empresas la comprueban las pruebas de `app/tests/security/`.

El artefacto `zap-report` conserva durante 30 días el JSON, el HTML, la cobertura por operación y el contrato analizado.
