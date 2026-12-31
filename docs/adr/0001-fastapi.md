# ADR 0001: FastAPI para la API

- Estado: aceptada
- Fecha: 2026-12-26, implementada desde el [PR #5](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/5)

## Contexto

La prueba deja el stack libre y pide una aplicación mínima. ZAP debe cubrir al menos el 80 % de su contrato OpenAPI, así que el contrato tiene que describir lo que la API hace de verdad.

## Decisión

Usar FastAPI con Python 3.13. La API no tiene frontend: se demuestra con Swagger en `/docs`.

## Alternativas

- **Express o Spring Boot.** También sirven para una API de este tamaño. Se prefirió FastAPI porque genera el contrato a partir del código, sin una herramienta adicional.
- **Agregar un frontend.** Los controles y el DAST se demuestran sobre la API. Sería más código que mantener sin cubrir un requisito.

## Consecuencias

- [`app/openapi.yaml`](../../app/openapi.yaml) se genera desde el código y una [prueba](../../app/tests/test_openapi.py) falla si deja de coincidir.
- Pydantic valida cada entrada. Los campos no permitidos se rechazan con un 422.
- La página `/docs` original de FastAPI no permite declarar integridad para sus archivos externos. Hubo que [reemplazarla](../../app/api/docs.py) para corregir hallazgos de ZAP.
