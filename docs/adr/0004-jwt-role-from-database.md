# ADR 0004: JWT corto y rol leído de la base

- Estado: aceptada
- Fecha: 2026-12-29, implementada en los PR [#16](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/16) y [#18](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/18)

## Contexto

La API debe rechazar tokens sin firma o firmados con una clave vacía, y ningún usuario debe alcanzar los datos de otro. El enunciado no fija el algoritmo, la duración ni dónde guardar el rol.

## Decisión

- Firmar con HS256 y una clave de al menos 32 bytes. El algoritmo está fijo en [`tokens.py`](../../app/security/tokens.py), porque el de la cabecera del token lo elige quien lo envía.
- Emitir tokens de 30 minutos que identifican al usuario, pero no incluyen su rol.
- Leer el usuario y su rol de la base en cada petición.
- Decidir en un solo módulo, [`authorization.py`](../../app/security/authorization.py), qué registros puede ver cada usuario. Un registro ajeno responde 404, igual que uno inexistente.

## Alternativas

- **Guardar el rol en el token.** Ahorra una consulta, pero un permiso retirado seguiría vigente hasta que el token venza.
- **Comprobar permisos en cada endpoint.** Basta olvidar una comprobación para exponer datos.

## Consecuencias

- Un cambio de rol se aplica en la siguiente petición.
- Cada petición autenticada consulta la base.
- No hay revocación individual: un token robado sirve hasta 30 minutos, salvo que se elimine la cuenta o se cambie la clave para todos.
- HS256 usa la misma clave para firmar y verificar. Si otro servicio tuviera que validar tokens, convendría un algoritmo asimétrico.
