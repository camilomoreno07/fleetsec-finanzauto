# Hardening de AWS con Terraform

El módulo [`modules/security-baseline`](modules/security-baseline/) define la infraestructura segura de FleetSec. La tabla CIS, ISO 27001 y Ley 1581 está en el [README principal](../README.md#entregable-03-cumplimiento-de-aws).

## Cómo se validó

Todo se ejecutó en local, sin cuenta de AWS y sin `apply` sobre infraestructura real.

| Comprobación | Resultado | Salida |
|---|---|---|
| `terraform validate` | Sin errores | [`terraform.txt`](evidence/terraform.txt) |
| `terraform test`, con proveedor simulado | 7 de 7 pruebas | [`terraform.txt`](evidence/terraform.txt) |
| `terraform plan`, contra AWS Emulator | 125 recursos por crear, sin errores | [`terraform.txt`](evidence/terraform.txt) y [`resources.txt`](evidence/resources.txt) |
| Checkov, SSH y RDP (bloquea el pipeline) | 16 aprobadas, 0 fallos | [`checkov-gate.json`](evidence/checkov-gate.json) |
| Checkov, todas las reglas (informativo) | 227 aprobadas, 34 fallos | [`checkov-full.json`](evidence/checkov-full.json) |

La primera línea de `terraform.txt` es el commit evaluado. Los JSON son un extracto del informe de Checkov. Para repetir el plan, sigue la [guía del entorno local](environments/local/README.md).

### Qué no comprueba el emulador

El plan demuestra que la configuración es coherente y que Terraform puede calcular los recursos. No demuestra que AWS los acepte ni que funcionen. Con una cuenta real faltaría comprobar:

- El puntaje de Security Hub. El objetivo es 80% o más y **no se ha medido**.
- Que root tenga MFA y no tenga claves de acceso.
- La entrega de logs y de alertas de extremo a extremo.
- Los certificados, el DNS y la lista de prefijos de CloudFront, que en el entorno local son ficticios.
- La Lambda que rota el secreto de la API. El módulo recibe su ARN, pero **su código no está en el repositorio**. La clave maestra de RDS usa la rotación administrada por AWS.

El módulo tampoco crea el servicio de ECS, solo su rol, su red y su grupo de destino.

## Decisiones

### Alertas

GuardDuty envía los hallazgos HIGH o superiores (severidad 7 o más) a un tema SNS en cada región. Las cuatro alarmas de CloudTrail usan el tema de la región principal.

- `alert_email` recibe las alertas. AWS envía un correo de confirmación por región y **no entrega nada hasta que se acepta**.
- Cada tema se cifra con una CMK de su región. La clave administrada `aws/sns` no sirve, porque su política no se puede editar para autorizar a EventBridge y CloudWatch.

### TLS en PostgreSQL

El enunciado pide `ssl=1`. En PostgreSQL, `ssl` habilita TLS, pero no impide conexiones sin cifrar. `rds.force_ssl=1` las rechaza, así que es el control más estricto y el que se configuró.

### WAF: COUNT o BLOCK

SQLi y KnownBadInputs conservan las acciones de AWS, que bloquean salvo unas pocas reglas de KnownBadInputs que AWS publica en COUNT. En CommonRuleSet:

| Reglas | Acción | Motivo |
|---|---|---|
| `SizeRestrictions_BODY` | COUNT | Bloquea cuerpos de más de 8 KB y la importación de telemetría admite XML de hasta 1 MB. La API aplica su propio límite. |
| Las demás de tamaño (`SizeRestrictions_*`) | BLOCK | La API no necesita rutas, cookies ni consultas largas. |
| `CrossSiteScripting_*` | BLOCK | Ningún campo de la API necesita HTML ni scripts. |
| `GenericLFI_*`, `GenericRFI_*`, `RestrictedExtensions_*` | BLOCK | Refuerzan la protección de la descarga de documentos. |
| `EC2MetaDataSSRF_*` | BLOCK | Refuerzan la protección de la consulta a proveedores. |
| `NoUserAgent_HEADER`, `UserAgent_BadBots_HEADER` | BLOCK | Los clientes legítimos se identifican. Un integrador sin `User-Agent` debe corregirlo. |

La excepción de tamaño se registró el 2026-12-29 y su responsable es Camilo Moreno. WAF solo inspecciona el comienzo de un cuerpo grande, por lo que la validación de la API sigue siendo necesaria. Antes de producción conviene observar todo el grupo en COUNT con tráfico real para encontrar falsos positivos.

### Bloqueo por país y usuarios con VPN

Solo se admite tráfico de Colombia, Perú y Estados Unidos, tanto en CloudFront como en WAF.

- **Impacto:** un usuario legítimo cuya VPN salga por otro país recibe un 403. A la inversa, un atacante con una VPN en Colombia pasa el filtro. El bloqueo reduce ruido, pero no reemplaza la autenticación.
- **Primera opción:** usar la VPN corporativa con salida en un país permitido. No requiere cambiar reglas.
- **Excepción:** si no es posible, autorizar una IP fija mediante un IP set de WAF, con solicitante, motivo, responsable y vencimiento de 30 días como máximo. No se aceptan rangos de VPN comerciales.
- **Límite actual:** el IP set no está implementado. Además, CloudFront aplica su propio bloqueo por país, así que habría que dejar ese control solo en WAF para que la excepción funcione.

## Fallos de Checkov

Ninguno se suprimió. El pipeline solo bloquea SSH y RDP abiertos, como pide el enunciado.

**El control existe, pero Checkov no lo reconoce (7).** Se comprobó en el código.

| Regla | Dónde está el control |
|---|---|
| `CKV2_AWS_64` (3) | Las CMK definen su política en `storage.tf`. |
| `CKV2_AWS_47`, `CKV2_AWS_76` (2) | Ambos WAF incluyen KnownBadInputs, que cubre Log4j. |
| `CKV2_AWS_1` (1) | La NACL se asocia con `subnet_ids` en `network.tf`. |
| `CKV2_AWS_32` (1) | CloudFront usa una política administrada de cabeceras en `edge.tf`. |

**Pendientes antes de producción (13).** Son mejoras reales.

| Regla | Qué falta |
|---|---|
| `CKV_AWS_18` (4) | Registro de accesos de S3. |
| `CKV2_AWS_31` (2), `CKV_AWS_86`, `CKV_AWS_91` | Logs de WAF, CloudFront y ALB. |
| `CKV_AWS_158` (2) | Cifrar con CMK los logs de CloudWatch. Hoy usan el cifrado predeterminado de AWS. |
| `CKV_AWS_378` | TLS entre el ALB y la API. Hoy ese tramo usa HTTP dentro de la VPC. |
| `CKV_AWS_118`, `CKV_AWS_353` | Monitoreo detallado de RDS. |

**No se aplican en este alcance (14).** El enunciado no los pide.

| Regla | Motivo |
|---|---|
| `CKV_AWS_144` (4) | La réplica entre regiones copiaría datos personales a otra región. Requiere una decisión de negocio. |
| `CKV2_AWS_62` (4) | Ningún proceso consume eventos de S3. |
| `CKV_AWS_161` | La API usa una credencial de Secrets Manager con rotación. |
| `CKV_AWS_252` | Las alarmas ya notifican por CloudWatch y SNS. |
| `CKV_AWS_305`, `CKV_AWS_310` | Es una API sin página de inicio y con un único origen. |
| `CKV2_AWS_3` | Se modela una sola cuenta, sin AWS Organizations. |
| `CKV2_AWS_5` | El security group de la API se asigna al desplegar el servicio de ECS, que no forma parte del módulo. |
