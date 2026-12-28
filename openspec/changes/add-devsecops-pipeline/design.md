## Context

El Makefile de la API segura ya crea una base temporal y ejecuta Pytest con Docker Compose.

## Decisions

Ejecutar `make test` en un runner independiente evita compartir credenciales o datos con la demostración. El gate evalúa los resultados de los dos trabajos incluso si uno falla.
