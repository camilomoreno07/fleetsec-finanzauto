# Cambio urgente con doble aprobación

Una emergencia permite solicitar una intervención operativa fuera de la ventana ordinaria. El procedimiento registra la decisión en Git y en un Issue CRITICAL. Los seis controles habituales siguen siendo obligatorios. La autorización no concede permisos en AWS, no despliega la aplicación y no convierte un análisis fallido en un resultado exitoso.

## Solicitud

1. Comprueba que la política ya está integrada en `main`. Abre una rama del mismo repositorio. Incluye el cambio urgente y un único archivo nuevo en `security/break-glass/BG-YYYYMMDD-NN.json`. Usa la fecha UTC de apertura y un consecutivo de dos a seis dígitos. Conserva los registros anteriores.
2. Indica tu usuario de GitHub sin arroba en `owner`. Usa horas UTC reales y una ventana de hasta 24 horas. Explica el motivo, el alcance y la reversión en un máximo de 500 caracteres por campo. Excluye secretos, datos personales y detalles sensibles.
3. Abre el PR hacia `main` y márcalo listo para revisión. Los cambios de política se tramitan por separado. El primer PR que instala este mecanismo no genera una emergencia.

Ejemplo ilustrativo con fechas de muestra que deben reemplazarse antes de usarlo.

```json
{
  "reason": "Interrupción del reporte de flota tras la última entrega",
  "owner": "camilomoreno07",
  "scope": "Restaurar la configuración anterior de generación de reportes",
  "rollback": "Revertir el commit de configuración y comprobar el estado de la API",
  "created_at": "2026-12-30T12:00:00Z",
  "expires_at": "2026-12-30T14:00:00Z"
}
```

## Decisión y seguimiento

El workflow [de notificación](../.github/workflows/break-glass.yml) utiliza el verificador de la rama base. Lee el JSON mediante la API como datos. Solo este workflow recibe escritura en Issues. Crea la etiqueta CRITICAL si hace falta y abre un Issue por PR y commit. Cada revisión nueva de código requiere su propio Issue. Marca los anteriores como sustituidos y ciérralos tras comprobar el nuevo registro.

[CODEOWNERS](../.github/CODEOWNERS) identifica a FranzFerro y camorenopi. GitHub puede satisfacer la revisión de propietarios con una sola persona. Por eso el [verificador](../scripts/break_glass.py) comprueba ambas decisiones por separado. El autor de una emergencia debe ser una tercera persona. Confirma que los dos revisores conservan acceso de escritura.

1. Cada propietario revisa el cambio, el registro y el plan de reversión. Ambos deben seleccionar **Approve** sobre el último commit. Los comentarios no cuentan como aprobaciones. Una retirada o solicitud de cambios invalida la aprobación correspondiente.
2. El [Security Gate](../.github/workflows/devsecops.yml) falla mientras falte el Issue abierto del bot o cualquiera de las aprobaciones. Cada revisión enviada o descartada vuelve a ejecutar DevSecOps. Comprueba la ejecución más reciente del SHA actual. Si la notificación termina después de la comprobación, vuelve a ejecutar el job fallido.
3. Antes del merge comprueba manualmente la vigencia, el Issue, las dos revisiones y los controles en verde. Si caduca la ventana, actualiza la solicitud en el PR abierto y solicita las dos revisiones de nuevo. Si se cancela la intervención, cierra el PR sin integrar y anota la cancelación en el Issue.
4. Conserva el JSON en el historial de Git. En el Issue registra la hora, los enlaces al PR, las dos revisiones, la ejecución y el commit integrado, el resultado y el seguimiento. Si hace falta revertir, revierte el cambio operativo en otro PR conservando el registro. Cierra el Issue tras verificar la recuperación.

## Límites y validación

La [limitación del repositorio privado](security/known-limitations.md) permite integrar manualmente con checks fallidos. Un push directo a main ejecuta los escáneres, pero carece del contexto de aprobación de un PR. La caducidad y el cierre del Issue se comprueban al ejecutar el gate. Un resultado anterior no se actualiza automáticamente al pasar el tiempo o cerrar el Issue. Vuelve a ejecutar el gate justo antes de integrar. La protección efectiva de rama sigue pendiente.

Para comprobar la lógica sin llamadas de escritura ejecuta `python3 scripts/test_break_glass.py` con Python 3.11 o posterior. La prueba de extremo a extremo requiere una solicitud real o un ejercicio identificado como simulacro, un Issue del bot y dos revisiones independientes. Conserva los enlaces reales. Para un simulacro sin cambio operativo, cierra el PR sin integrar y conserva el PR y el Issue como evidencia del ejercicio.
