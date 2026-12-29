# Análisis estático de la API

El trabajo `Semgrep - SAST` prueba las dos reglas de FleetSec y analiza `app/`. Descarga las [reglas oficiales](https://github.com/semgrep/semgrep-rules/tree/bcee624f7732fd29d7fea9a3256a4aa9d3a9bbe3/python) por commit para Python, FastAPI, SQLAlchemy, JWT, criptografía y Requests. Después ejecuta Semgrep en Docker sin red y con los directorios montados en modo de solo lectura.

El resumen de GitHub Actions muestra el número de archivos y los hallazgos por severidad. El artefacto `semgrep-report` conserva el JSON durante 30 días. Para conocer el alcance real de cada ejecución, consulta `paths.scanned` en ese archivo.

| Resultado | Decisión |
|---|---|
| CRITICAL, HIGH o ERROR | Falla el trabajo y el Security Gate. |
| MEDIUM, WARNING, LOW o INFO | Se registra para revisión. |
| Severidad desconocida, error del análisis, informe ausente o cero archivos | Falla el trabajo. |

## Excepciones

Actualmente no hay excepciones. El análisis ignora las solicitudes de supresión en comentarios `nosem`. Si un hallazgo parece un falso positivo, documenta en un PR la regla, la ubicación, la justificación, la fecha, el responsable y el vencimiento. Adjunta evidencia y solicita revisión.

La documentación por sí sola no cambia el resultado. Hasta que se corrija el código o se apruebe e implemente un ajuste específico y probado de la política, el hallazgo bloqueante sigue fallando. No desactives reglas completas para resolver un caso individual.
