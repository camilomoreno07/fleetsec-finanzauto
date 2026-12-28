# Limitaciones conocidas

## El Security Gate no bloquea el merge

- **Estado:** abierta, aceptada temporalmente
- **Registrada:** 28 de diciembre de 2026
- **Causa:** el repositorio es privado y la API de rulesets responde HTTP 403 por las limitaciones del plan de GitHub.
- **Efecto:** `Security Gate` falla y marca el PR en rojo, pero GitHub permite integrarlo.
- **Evidencia:** en el PR #2, "Squash and merge" seguía disponible con los dos checks fallidos.
- **Compensación:** no se integra ningún PR sin `Security Gate` en verde. Es un control manual. El pipeline también corre en cada push a `main`, por lo que detecta un incumplimiento, pero no lo evita.
- **Cierre:** exigir PR y el check `Security Gate` en `main` cuando el plan lo permita.
