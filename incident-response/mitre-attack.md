# FS-04 · MITRE ATT&CK Enterprise v14

Identificadores y nombres cotejados con el [catálogo STIX 14.1](https://github.com/mitre-attack/attack-stix-data/blob/master/enterprise-attack/enterprise-attack-14.1.json). Una correspondencia orienta la respuesta. Las hipótesis no cuentan como ejecución confirmada.

| ID | Nombre oficial | Manifestación y confianza | Control de mitigación |
|---|---|---|---|
| T1078.004 | Cloud Accounts | T+00:00. Login de consola confirmado. Uso ilícito de credenciales aún probable. | Federación, MFA resistente al phishing y alertas por inicio anómalo. |
| T1098.001 | Additional Cloud Credentials | T+00:15. Se añade acceso mediante contraseña a una identidad de servicio existente. | Restringir CreateLoginProfile para cuentas de servicio y migrar a roles. |
| T1098.003 | Additional Cloud Roles | T+00:22. Permisos administrativos añadidos mediante política gestionada, sin evidencia de creación de un rol nuevo. | Límite de permisos, protección de políticas privilegiadas y doble aprobación. |
| T1530 | Data from Cloud Storage | T+00:35. Lecturas masivas observadas en el bucket de conductores. | Acotar acceso por prefijo, habilitar eventos de datos y alertar por volumen y actor. |
| T1562.008 | Disable or Modify Cloud Logs | T+01:45. Intento de borrar la traza, bloqueado por SCP. | Mantener SCP, trail organizacional, alarmas y retención inmutable independiente. |
| T1610 | Deploy Container | T+01:40. Posible preparación. Solo se observó registro de definición. Confirmar tareas iniciadas antes de atribuir ejecución. | Autorizar registros de confianza, validar firma y fijar digest antes de desplegar. |
| T1048.003 | Exfiltration Over Unencrypted Non-C2 Protocol | T+01:50. Hipótesis por alerta DNS. Confirmar contenido, transporte y canal independiente antes de clasificar. | Restringir resolutores, registrar consultas y controlar dominios de salida. |

El flujo al puerto 443 se mantiene sin asignación específica hasta identificar protocolo, destino lógico y relación con el canal de control.
