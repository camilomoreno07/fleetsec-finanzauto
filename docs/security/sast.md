# Análisis estático de la API

El trabajo `Semgrep - SAST` prueba las dos reglas de FleetSec y analiza `app/`. Descarga las [reglas oficiales](https://github.com/semgrep/semgrep-rules/tree/bcee624f7732fd29d7fea9a3256a4aa9d3a9bbe3/python) por commit para Python, FastAPI, SQLAlchemy, JWT, criptografía y Requests. Después ejecuta Semgrep en Docker sin red y con los directorios montados en modo de solo lectura.

El resumen de GitHub Actions muestra el número de archivos y los hallazgos por severidad. El artefacto `semgrep-report` conserva el JSON durante 30 días. Para conocer el alcance real de cada ejecución, consulta `paths.scanned` en ese archivo.

| Resultado | Decisión |
|---|---|
| CRITICAL, HIGH o ERROR | Falla el trabajo y el Security Gate. |
| MEDIUM, WARNING, LOW o INFO | Se registra para revisión. |
| Severidad desconocida, error del análisis, informe ausente o cero archivos | Falla el trabajo. |

## Reglas propias de FleetSec

Las dos reglas tienen severidad HIGH.

- `fleetsec-require-tls-verification` detecta `verify=False` en los constructores `httpx2.AsyncClient` y `httpx2.Client`. La consulta a proveedores de `app/api/integrations.py` conserva la verificación predeterminada. `trust_env=False` controla el uso de la configuración del entorno y no desactiva la verificación del certificado.
- `fleetsec-no-print` detecta llamadas a `print()` que evitan el filtro de datos sensibles del sistema de registros.

Los ejemplos de `security/semgrep/fleetsec.py` se analizan sin ejecutarlos. La regla TLS revisa el argumento del constructor. No valida certificados en tiempo de ejecución.

## Excepciones

Actualmente no hay excepciones. El análisis ignora las solicitudes de supresión en comentarios `nosem`. Si un hallazgo parece un falso positivo, documenta en un PR la regla, la ubicación, la justificación, la fecha, el responsable y el vencimiento. Adjunta evidencia y solicita revisión.

La documentación por sí sola no cambia el resultado. Hasta que se corrija el código o se apruebe e implemente un ajuste específico y probado de la política, el hallazgo bloqueante sigue fallando. No desactives reglas completas para resolver un caso individual.
