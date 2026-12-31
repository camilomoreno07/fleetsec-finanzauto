# ADR 0007: Doble aprobación de emergencia verificada por el pipeline

- Estado: aceptada
- Fecha: 2026-12-30, implementada en el [PR #31](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/31)

## Contexto

Un cambio de emergencia necesita dos aprobadores definidos en CODEOWNERS, un Issue CRITICAL y un registro en el historial. GitHub puede dar por cumplida la revisión de propietarios con una sola persona. Además, el plan actual del repositorio privado no permite proteger `main`.

## Decisión

- Registrar cada emergencia en un archivo JSON con motivo, alcance, reversión y una ventana máxima de 24 horas.
- Hacer que el Security Gate compruebe con un [script](../../scripts/break_glass.py) las dos aprobaciones sobre el último commit y el Issue abierto.
- Mantener activos todos los análisis. La emergencia autoriza el cambio, pero no convierte un fallo en un resultado aprobado.

## Alternativas

- **Confiar solo en CODEOWNERS.** No garantiza dos personas distintas.
- **Permitir que la emergencia omita los análisis.** Es más rápido, pero desactiva los controles cuando hay más presión para equivocarse.

## Consecuencias

- El gate ejecuta la versión del script que ya está en `main`, no la que proponga el PR. Una solicitud de emergencia tampoco puede modificar los workflows ni CODEOWNERS.
- El [simulacro](../break-glass.md#simulacro-del-30-de-diciembre-de-2026) comprobó el rechazo con cero y una aprobación, y la aceptación con dos.
- Un gate en rojo **no impide** el merge en GitHub. Quien integra debe comprobarlo. Es una [limitación conocida](../security/known-limitations.md) hasta que se pueda proteger la rama.
