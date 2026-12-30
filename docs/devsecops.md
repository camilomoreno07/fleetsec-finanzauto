# Operación del pipeline DevSecOps

El 30 de diciembre de 2026, la [ejecución #75](https://github.com/camilomoreno07/fleetsec-finanzauto/actions/runs/52780268885) del [PR #36](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/36) completó los nueve trabajos, incluido el [DAST autenticado](security/dast.md), en **4 minutos y 10 segundos**. El límite es de **15 minutos**. Corresponde al commit [`67069bf`](https://github.com/camilomoreno07/fleetsec-finanzauto/blob/67069bf5c994909f58362a44f1453e3e7585ed53/.github/workflows/devsecops.yml), en su primer intento, y publicó siete artefactos.

## Dónde se ahorra tiempo

- **Ejecución en paralelo.** Los siete trabajos de análisis son independientes y empiezan en cuanto hay ejecutores disponibles. Solo esperan el que abre Issues, que necesita el informe de ZAP, y Security Gate, que exige los ocho resultados mediante `needs`. Un fallo, una omisión o una cancelación impide que el gate apruebe.
- **Una construcción de la imagen de ejecución.** El trabajo de imagen construye el objetivo `runtime` y exporta `runtime.tar` una vez. Trivy lee el mismo archivo para el informe de vulnerabilidades y para el SBOM CycloneDX. Así se evita una segunda construcción y ambos informes corresponden a la misma imagen.
- **Límites en ZAP.** El escaneo inicia sesión una sola vez, usa cuatro hilos y dedica como máximo un minuto a cada regla. La de XSS en el DOM llega a ese límite y queda incompleta. Es el costo de acortar el trabajo más lento.
- **Cancelación de ejecuciones superadas.** El grupo de concurrencia combina el workflow y la referencia de GitHub. Para eventos distintos de `push`, una ejecución nueva puede cancelar otra en curso del mismo grupo. Esto evita consumir minutos en revisiones anteriores. Los eventos de revisión pueden generar ejecuciones adicionales.

El [workflow](../.github/workflows/devsecops.yml) de la medición no configura una caché persistente entre ejecuciones ni escaneo incremental por diferencias. Gitleaks descarga el historial completo y examina el historial alcanzable desde `HEAD`. Semgrep analiza `app/`. La selección de un directorio limita el alcance, pero no selecciona únicamente archivos modificados.

## Cómo interpretar la medición

Los siete trabajos de análisis comenzaron a las 15:24:56 UTC. Los tiempos se obtienen restando el inicio al fin de cada trabajo en GitHub Actions.

| Trabajo | Duración |
| --- | ---: |
| Gitleaks | 13 s |
| Checkov | 28 s |
| Trivy SCA | 37 s |
| Semgrep | 43 s |
| Trivy Image y SBOM | 50 s |
| Pytest con PostgreSQL | 71 s |
| ZAP, DAST autenticado | 224 s |
| ZAP, Issues MEDIUM | 10 s |
| Security Gate | 8 s |

ZAP determina la duración total: los otros seis análisis terminaron antes de las 15:26:08. Los trabajos se solapan, así que sumar las filas contaría varias veces los mismos segundos. Para medir el flujo se usa el intervalo entre el inicio de la ejecución y su actualización al finalizar, de 15:24:53 a 15:29:03 UTC.

Como referencia, la [ejecución #69](https://github.com/camilomoreno07/fleetsec-finanzauto/actions/runs/52770897456), anterior al DAST, tardó 70 segundos con siete trabajos.

Los datos se pueden consultar con GitHub CLI desde la raíz del repositorio.

```sh
gh run view 52780268885 --json url,headSha,event,attempt,startedAt,updatedAt,conclusion,jobs
```

Para revisar la doble autorización, consultar el [simulacro de emergencia](break-glass.md#simulacro-del-30-de-diciembre-de-2026).
