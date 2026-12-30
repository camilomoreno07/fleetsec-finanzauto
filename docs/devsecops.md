# Operación del pipeline DevSecOps

El 30 de diciembre de 2026, la [ejecución #69](https://github.com/camilomoreno07/fleetsec-finanzauto/actions/runs/52770897456) de `main` completó siete trabajos en **70 segundos** y publicó seis artefactos. Esta medición corresponde al [workflow de esa revisión](https://github.com/camilomoreno07/fleetsec-finanzauto/blob/3c20ff5d50c2a41909c2122f801faa43962d696d/.github/workflows/devsecops.yml), sin DAST. Queda pendiente comprobar el límite de **15 minutos** con todos los controles activos.

## Dónde se ahorra tiempo

- **Ejecución en paralelo.** Los seis trabajos independientes pueden empezar en cuanto haya ejecutores disponibles. Solo Security Gate espera los seis resultados mediante `needs`. Un fallo, una omisión o una cancelación impide que el gate apruebe.
- **Una construcción de la imagen de ejecución.** El trabajo de imagen construye el objetivo `runtime` y exporta `runtime.tar` una vez. Trivy lee el mismo archivo para el informe de vulnerabilidades y para el SBOM CycloneDX. Así se evita una segunda construcción y ambos informes corresponden a la misma imagen.
- **Cancelación de ejecuciones superadas.** El grupo de concurrencia combina el workflow y la referencia de GitHub. Para eventos distintos de `push`, una ejecución nueva puede cancelar otra en curso del mismo grupo. Esto evita consumir minutos en revisiones anteriores. Los eventos de revisión pueden generar ejecuciones adicionales.

El [workflow](../.github/workflows/devsecops.yml) de la medición no configura una caché persistente entre ejecuciones ni escaneo incremental por diferencias. Gitleaks descarga el historial completo y examina el historial alcanzable desde `HEAD`. Semgrep analiza `app/`. La selección de un directorio limita el alcance, pero no selecciona únicamente archivos modificados.

## Cómo interpretar la medición

Los seis trabajos comenzaron a las 14:32:51 UTC. Los tiempos se obtienen restando el inicio al fin de cada trabajo en GitHub Actions.

| Trabajo | Duración |
| --- | ---: |
| Gitleaks | 18 s |
| Checkov | 31 s |
| Trivy SCA | 36 s |
| Trivy Image y SBOM | 49 s |
| Semgrep | 54 s |
| Pytest con PostgreSQL | 59 s |
| Security Gate | 4 s |

Pytest terminó el último de los seis a las 14:33:50 UTC. El gate empezó a las 14:33:53 y terminó a las 14:33:57. Los trabajos se solapan. Para medir el flujo se usa el intervalo entre el inicio de la ejecución y su actualización al finalizar, de 14:32:48 a 14:33:58 UTC. Sumar las filas contaría varias veces los mismos segundos.

## Verificación final pendiente

1. Elegir una ejecución exitosa de principio a fin, con DAST y todos los demás controles activos. Comprobar que el gate exige sus resultados. Un reintento de un solo trabajo no representa el tiempo total.
2. Registrar el enlace, SHA, evento, intento y duración de la ejecución. Desde la raíz del repositorio se pueden consultar los datos con GitHub CLI, sustituyendo el ID de referencia por el de la ejecución final.

   ```sh
   gh run view 52770897456 --json url,headSha,event,attempt,startedAt,updatedAt,conclusion,jobs
   ```

3. Comparar el tiempo transcurrido con 900 segundos. Si lo supera, identificar el trabajo que retrasó al gate y repetir la medición después de optimizar. Mantener los controles activos.

Para revisar la doble autorización, consultar el [simulacro de emergencia](break-glass.md#simulacro-del-30-de-diciembre-de-2026).
