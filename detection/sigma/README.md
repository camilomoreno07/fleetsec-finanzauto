# Detecciones de FleetSec

Validación local desde la raíz, con Python 3.13 y un entorno temporal. Solo ejecutar reglas propias revisadas. El verificador compila Sigma a consultas SQLite y las evalúa con datos sintéticos en memoria, sin conectarse a AWS. Usar Python sin optimización para activar las aserciones.

```bash
VENV=$(mktemp -d)
python3 -m venv "$VENV"
"$VENV/bin/pip" install sigma-cli==4.2.0 pySigma==2.5.0 pySigma-backend-sqlite==2.4.0
"$VENV/bin/sigma" check detection/sigma/*.yml
"$VENV/bin/python" detection/sigma/verify.py
```

Resultado local del 29 de diciembre de 2026. Cero errores, cero errores de condición y cero observaciones. Pasaron 20 comprobaciones de cuatro detecciones. Los cinco documentos YAML corresponden a tres reglas simples y un par de selección y correlación.

## Contrato de ingesta y respuesta

Separar los flujos por logsource antes de evaluar. En CloudTrail desanidar Records, deduplicar por eventID y conservar eventTime UTC ISO 8601 también como timestamp. Mapear requestParameters.policyArn y requestParameters.bucketName a policyArn y bucketName, y userIdentity.type y userIdentity.principalId a identityType y principalId. Mantener eventSource, eventName y errorCode. Separar cuentas por accountId en el colector. Habilitar eventos de datos de lectura de S3 para el bucket relevante.

| Regla | Comprobación y actuación del SOC |
|---|---|
| IAM | Intervalo [00:00, 06:00) UTC. Comparar con aprobación y resultado de la API. Las horas relativas del ejercicio no permiten afirmar que se activó. |
| CloudTrail | Una solicitud DeleteTrail, incluso denegada, es crítica. Revisar identidad, SCP y continuidad de entrega. |
| FleetSec | Usar event y query del JSON de app/security/logs.py. El formateador ya decodifica y redacta. Correlacionar por request_id y estado HTTP. Una coincidencia textual no demuestra acceso a datos. |
| S3 | Alerta adicional desde la llamada 101 en cinco minutos para el mismo principal IAM y bucket. Se cuentan intentos, no objetos únicos. Contrastar éxitos, bytes y procesos aprobados. La cifra agregada de ocho minutos carece del detalle de actor requerido. |

Antes de producción validar la traducción al SIEM elegido, campos nulos, zona horaria, ventanas entre lotes y duplicados. No importar una excepción solo por aparecer en falsepositives.
