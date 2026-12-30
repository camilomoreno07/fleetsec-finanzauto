# FS-04 · Decisiones a las dos horas del incidente

Ejercicio de mesa para FleetSec. La cronología y los volúmenes proceden del enunciado, página 3. No se dispone de una cuenta afectada ni de evidencia forense original. Los comandos documentan una intervención propuesta. No se ha realizado una contención real.

| Destinatario | Documento | Decisión |
|---|---|---|
| Dirección | [Resumen de una página](executive-summary/CEO.pdf) · [Texto](executive-summary/README.md) | Autorizar contención y comunicación |
| Seguridad y Plataforma | [Playbook de contención](playbooks/containment.md) | Qué suspender, cómo comprobarlo y cuándo revertir |
| Custodio | [Registro forense](forensic/README.md) | Qué conservar y cómo acreditar integridad |
| Investigación | [Análisis causal](rca/README.md) · [ATT&CK v14](mitre-attack.md) | Qué se observó y qué falta confirmar |
| Responsables de área | [Plan de remediación](remediation-plan.md) | Prioridad, esfuerzo y evidencia de cierre |

El inventario y las detecciones se entregan por separado en el [PR de detección](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/27). Los ejemplos operativos se revisaron con Bash y la ayuda local de AWS CLI v2. No se han validado permisos ni cambios en una cuenta real.
