# Recuperación y reducción del riesgo

Tiempos propuestos desde la recepción de la alerta. El esfuerzo se expresa en horas-persona y puede repartirse entre equipos. Los plazos legales corren independientemente del orden técnico de las tareas.

| Prioridad | Ventana | Acción | Responsable | Esfuerzo | Criterio de cierre |
|---|---|---|---|---|---|
| P1 | 0–1 h | Abrir crisis, revisar alerta previa y activar Privacidad | Jefe de incidente y Jurídica | 3 h | Responsable, cronología, canal de reporte y vencimiento registrados |
| P1 | 0–2 h | Contener identidades y sesiones, aislar activos confirmados y congelar despliegues | IAM y Redes | 8 h | Sin nuevas operaciones indebidas ni egreso sospechoso. Estado original preservado |
| P1 | 0–4 h | Conservar registros y discos, inventariar objetos consultados y tareas ECS | Forense y Datos | 12 h | Custodia firmada, integridad verificada y primera estimación de titulares |
| P1 | Desde la primera hora | Tramitar reporte SIC, valorar comunicación a titulares y coordinar mensajes | Jurídica y Privacidad | 8 h iniciales | Radicado y registro de decisiones antes del plazo aplicable |
| P2 | 1–3 días | Reemplazar cargas con versiones confiables, rotar secretos afectados y migrar el servicio a un rol | Plataforma e IAM | 24 h | Prueba funcional, privilegios mínimos y 24 h de vigilancia sin recurrencia |
| P2 | 1–5 días | Acotar permisos S3 y KMS, activar eventos de datos y verificar entrega centralizada | Datos y Seguridad | 20 h | Lectura permitida y denegada trazables, alertas y custodia comprobadas |
| P2 | 1–5 días | Integrar detecciones en SIEM, revisar límites y validar avisos de guardia | SOC | 16 h | Eventos de prueba disparan avisos al responsable y quedan en un ticket |
| P3 | 2–4 semanas | Exigir imágenes verificadas por digest y restringir salida web y DNS | Plataforma y Redes | 40 h | Cambios no autorizados rechazados en pruebas y excepciones con caducidad |
| P3 | En 30 días | Ensayar de nuevo el incidente y revisar por qué no se escaló antes | CISO y Continuidad | 16 h | Acta del ejercicio, tiempos medidos y responsables de pendientes |

Jurídica verificará la obligación según el rol de FleetSec y su situación frente al Registro Nacional de Bases de Datos. Registrar detección y comunicación al área competente, incluyendo el aviso de hace 48 h. No hay fecha absoluta para calcular el vencimiento. Consultar la [Circular Única de la SIC, título V](https://sedeelectronica.sic.gov.co/sites/default/files/normativa/T%C3%ADtulo%20V%20Versi%C3%B3n%2029-09-2022.pdf) y la [Ley 1581 de 2012, arts. 17 y 18](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=49981).
