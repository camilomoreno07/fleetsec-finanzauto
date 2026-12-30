# Registro de custodia · FS-04

Plantilla sin rellenar. El caso aporta una cronología, sin objetos forenses originales. Guardar el expediente real fuera de Git en una cuenta de acceso restringido. Usar UTC y un identificador de adquisición por objeto. Conservar originales inmutables y analizar copias.

## Orden de adquisición

1. Abrir el expediente al recibir la alerta. Registrar reloj, responsables y autorización. Capturar estado volátil que sea viable sin prolongar una fuga. Evitar reinicios. Anotar cada cambio de contención con su hora y actor.
2. Desde al menos 48 horas antes de T+00 hasta confirmar contención, preservar hallazgos originales de GuardDuty, CloudTrail en todas las regiones y sus digest, eventos de datos S3 si estaban activos, contexto KMS, VPC Flow Logs, consultas de Route 53 Resolver, interfaces, revisiones ECS y eventos de tareas. Anotar fuentes ausentes o intervalos sin datos. El historial administrativo por sí solo no cubre GetObject.
3. Crear instantáneas de todos los volúmenes EBS y conservar su relación con el activo. Confirmar cifrado, estado, cuenta y permisos. Seguir el [paso 5 del playbook](../playbooks/containment.md).
4. Depositar originales y manifiesto en almacenamiento de escritura única con identificadores de versión. Recalcular SHA-256 al recibir o transferir un archivo. Si difiere, inmovilizar ambas copias, registrar la excepción y repetir la adquisición.

| ID y UTC | Fuente, cuenta, región y versión | Intervalo y método | Operador y autorización | Bytes y SHA-256 o ID del snapshot | Destino, versión y retención | Resultado de verificación |
|---|---|---|---|---|---|---|
| Por asignar | | | | | | |

| ID y UTC | Entrega | Recibe | Motivo y alcance del acceso | Verificación y firma de ambas partes |
|---|---|---|---|---|
| Por asignar | | | | |
