# FleetSec · Inventario de indicadores

Caso de simulación FS-04, página 3 del enunciado. Recibimos la alerta en T+02:00. La alerta de credenciales de hace 48 horas es contexto previo, sin vínculo técnico confirmado. T+ expresa tiempo transcurrido. Faltan fecha y hora UTC absolutas para evaluar turnos o cruzar datos históricos.

| T+ | Fuente | Hecho comunicado | Interpretación o dato por confirmar |
|---|---|---|---|
| 00:00 | GuardDuty | UnauthorizedAccess:IAMUser/ConsoleLoginSuccess.B desde 185.220.101.22, Tor, AS213151 según el caso | Identificar principal inicial, MFA y sesión en ConsoleLogin. |
| 00:15 | CloudTrail | iam:CreateLoginProfile para svc-monitoring | El usuario es el destinatario. Falta identificar al actor que habilitó consola. |
| 00:22 | CloudTrail | iam:AttachUserPolicy, AdministratorAccess para svc-monitoring | Privilegios concedidos siete minutos después. Verificar políticas efectivas y SCP. |
| 00:35 | CloudTrail | 387 s3:GetObject en 8 min, fleetpay-prod-drivers, 45,7 GB | 48,375 solicitudes/min y 95,2 MB/s de media decimal. Contar claves únicas y éxitos. |
| 00:58 | CloudTrail | 12 kms:Decrypt en prod-data-key | Revisar contexto de cifrado. El evento es posterior a las lecturas. |
| 01:10 | VPC Flow Logs | 10.0.2.45:39201 → 185.220.101.22:443, unos 49 GB en 38 min | 21,5 MB/s, fin estimado T+01:48. El puerto no prueba el protocolo ni el contenido. |
| 01:40 | CloudTrail | ecs:RegisterTaskDefinition en producción con `docker.io/attacker/exfil:latest` | Registro confirmado. Correlacionar revisión, digest y tareas sin descargar la imagen. |
| 01:45 | CloudTrail | cloudtrail:DeleteTrail bloqueado por SCP | Preservar el rechazo y verificar continuidad del registro. |
| 01:50 | GuardDuty | Trojan:EC2/DNSDataExfiltration en i-0abc1234def56789 | Confirmar ENI, IP histórica y registros del resolutor. No se aporta dominio. |
| 02:00 | Operaciones | Recepción de la alerta | Abrir el incidente, asignar mando y registrar la hora real de conocimiento. |

No sumar las dos mediciones. Pueden solaparse y describen capas distintas. El número de peticiones tampoco equivale al de personas afectadas.

## Enriquecimiento consultado el 29 de diciembre de 2026 en Bogotá

- **185.220.101.22**. [IPinfo](https://ipinfo.io/185.220.101.22) y [AbuseIPDB](https://www.abuseipdb.com/check/185.220.101.22) sitúan la salida en Berlín, Alemania, AS60729, PTR berlin01.tor-exit.artikel10.org. AbuseIPDB la marca como salida Tor con reportes recientes de abuso. [OTX](https://otx.alienvault.com/api/v1/indicators/IPv4/185.220.101.22/general) devolvió 50 pulsos y Alemania, pero AS208294. Ejemplo de presencia en el feed, [Webscanners](https://otx.alienvault.com/pulse/5a7e3e70c44e7b48947593a7). Los ASN externos difieren de AS213151 en el caso. Mantener los tres con su procedencia hasta disponer del instante y del anuncio BGP histórico. Alta confianza en la observación de la IP en dos fuentes del caso, baja para atribuir una identidad. Una salida Tor puede ser compartida.
- **10.0.2.45**. Dirección privada [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918), sin geolocalización pública, ASN público ni reputación o presencia en feeds públicos atribuible a esta VPC. Esos campos son N/A. No se envió a terceros. Correlacionar inventario de interfaces, cuenta, región y Flow Logs en la ventana real antes de asociarla con EC2.

## Lista regional de GuardDuty

[guardduty.txt](guardduty.txt) contiene únicamente la IP pública. Es una señal para generar hallazgos, no un bloqueo. Revisar vigencia con el SOC cada 24 horas y retirar cuando cese la asociación. Registrar propietario, versión y motivo. No añadir una red completa ni una IP compartida a listas permanentes.

Procedimiento propuesto desde esta carpeta con AWS CLI v2 en Bash. Requiere cuenta administradora autorizada, detector regional activo, bucket privado de inteligencia en la región y permisos de lectura para GuardDuty. Verificar cuenta y región, permisos de KMS si aplica y que no exista una lista para el mismo caso. Usar un prefijo nuevo por versión. No se ejecutó contra AWS.

```bash
set -euo pipefail
: "${AWS_REGION:?}" "${TI_BUCKET:?}" "${DETECTOR_ID:?}" "${IR_ACCOUNT:?}"
export AWS_DEFAULT_REGION="$AWS_REGION"
test "$(aws sts get-caller-identity --query Account --output text)" = "$IR_ACCOUNT"
aws guardduty list-threat-intel-sets --detector-id "$DETECTOR_ID"
KEY="fs04/$(date -u +%Y%m%dT%H%M%SZ)/guardduty.txt"
aws s3 cp guardduty.txt "s3://$TI_BUCKET/$KEY" --only-show-errors
SET_ID=$(aws guardduty create-threat-intel-set --detector-id "$DETECTOR_ID" \
  --name FleetSec-FS04 --format TXT --activate \
  --location "https://s3.$AWS_REGION.amazonaws.com/$TI_BUCKET/$KEY" \
  --query ThreatIntelSetId --output text)
aws guardduty get-threat-intel-set --detector-id "$DETECTOR_ID" --threat-intel-set-id "$SET_ID"
```

Registrar SET_ID y repetir la consulta hasta ACTIVE. Si falla, comprobar acceso y formato. Repetir en cada región pertinente. Para retirar, usar `aws guardduty update-threat-intel-set --detector-id "$DETECTOR_ID" --threat-intel-set-id "$SET_ID" --no-activate` y comprobar INACTIVE. Conservar la versión en S3. [Guía de activación de AWS](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty-lists-create-activate.html).
