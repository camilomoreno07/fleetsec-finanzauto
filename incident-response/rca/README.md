# FS-04 · Análisis preliminar de causa raíz

**Severidad propuesta P1.** A T+02:00 hay acceso privilegiado y posible exposición de información de conductores. No se conoce el alcance final. Mando de incidente a cargo de Seguridad, con Plataforma, Privacidad y continuidad de negocio. Esta reconstrucción usa la página 3 del ejercicio, sin acceso a eventos originales.

## Vector y grado de confianza

La hipótesis principal es el uso indebido de una identidad AWS válida. La alerta del proveedor 48 horas antes y un inicio de consola exitoso desde una salida Tor justifican priorizarla. Confianza media. Faltan el usuario inicial, el resultado de MFA y la relación entre aquella alerta y esta sesión. Una clave programática expuesta no explica por sí sola un login de consola.

Una alternativa es el uso de una sesión ya autenticada o una actuación administrativa legítima coincidente con otro incidente. Contrastar ConsoleLogin, registros del proveedor de identidad, cambios aprobados y emisión de sesiones. No asignar las acciones al dueño de la IP ni suponer que el usuario existente cuyo acceso a consola se habilitó era el actor inicial.

## Reconstrucción y decisiones

| T+ | Observación | Correlación pendiente y decisión |
|---|---|---|
| 00:00 a 00:22 | Inicio desde Tor. A los 15 minutos se habilita el acceso de consola a svc-monitoring. Siete minutos después recibe AdministratorAccess. | Cruzar userIdentity, sessionIssuer, IP, userAgent, cuenta y eventos de cambio. Preservar el estado y contener la identidad confirmada. |
| 00:35 a 00:43 | 387 lecturas de fleetpay-prod-drivers, 45,7 GB. | Comparar principal y claves de objeto con inventario de datos y permisos. No inferir 387 registros personales. |
| 00:58 | Doce descifrados sobre prod-data-key. | Relacionar contexto KMS, región, servicio y recurso. El orden temporal no demuestra que permitieran las lecturas previas. |
| 01:10 a 01:48 | Egreso aproximado de 49 GB desde 10.0.2.45 hacia 185.220.101.22, que también figura en el login. | Buscar interfaz y recurso asociados en esa ventana. Contrastar bytes, flujos aceptados y registros de destino. No sumar los 49 GB y 45,7 GB. |
| 01:40 | Se registra una revisión ECS con una imagen externa mutable. | Congelar nuevos despliegues y comparar tareas y revisiones activas con el último digest aprobado. El egreso comenzó antes de este registro. |
| 01:45 | La SCP bloquea DeleteTrail. | El control preventivo funcionó. Revisar integridad, entrega y posibles brechas en el resto de las regiones. |
| 01:50 a 02:00 | GuardDuty advierte de posible salida de datos por DNS en i-0abc1234def56789. El equipo recibe el caso. | Revisar consultas del resolutor y vincular por ENI antes de unirlo al flujo de salida por el puerto 443. Tratar ambos activos por separado hasta confirmar. |

## Causas a validar

1. **Identidad.** Las operaciones sensibles llegaron a ejecutarse. Revisar quién podía habilitar perfiles y conceder privilegios, límites efectivos y controles de aprobación. La ausencia de MFA es una hipótesis.
2. **Datos.** La lectura en volumen indica una exposición potencial. Revisar permisos por prefijo, contexto de uso de claves y si el comportamiento se apartó del volumen histórico del servicio.
3. **Red y despliegue.** Se observó egreso y se admitió una definición externa. Verificar políticas de salida y admisión de imágenes. El registro por sí solo no prueba despliegue.
4. **Detección.** Transcurrieron dos horas desde la primera señal. Separar retraso de ingesta, triage y escalado mediante sellos de tiempo. Revisar el tratamiento de la alerta previa. GuardDuty sí emitió señales.

## Criterio de recuperación

El mando autoriza reapertura gradual cuando se han inventariado y saneado identidades y sesiones, se han preservado pruebas, las cargas coinciden con versiones confiables y han cesado los flujos sospechosos. Exigir prueba funcional con datos ficticios y vigilar 24 horas con alertas reforzadas. Reaislar si reaparecen indicadores. Privacidad gestiona los plazos de reporte de manera independiente del cierre técnico.
