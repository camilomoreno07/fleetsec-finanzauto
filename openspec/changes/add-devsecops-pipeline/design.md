## Context

El Makefile de la API segura ya crea una base temporal y ejecuta Pytest con Docker Compose.

## Decisions

Ejecutar `make test` en un runner independiente evita compartir credenciales o datos con la demostración. El gate evalúa los resultados de Gitleaks y Pytest incluso si uno falla.

Semgrep ejecuta reglas locales en un contenedor sin red, con código de solo lectura, y conserva el resultado JSON. El gate exige que los tres trabajos pasen. No se admiten supresiones en línea. Las excepciones requieren revisión con motivo, fecha y responsable.
