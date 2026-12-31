# ADR 0005: Límite de intentos de login en PostgreSQL

- Estado: aceptada
- Fecha: 2026-12-29, implementada en el [PR #17](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/17)

## Contexto

El login necesita un límite contra la fuerza bruta. El enunciado solo da una cifra para el WAF, 1.000 peticiones en 5 minutos por IP. Los valores de la API son decisión del proyecto.

## Decisión

Guardar los fallos en PostgreSQL y bloquear tras 5 fallos en 15 minutos para una misma cuenta e IP, o tras 20 en 5 minutos para una IP. La lógica está en [`rate_limit.py`](../../app/security/rate_limit.py).

## Alternativas

- **Contador en memoria.** Cada proceso tendría su propia cuenta y el límite real se multiplicaría.
- **Redis.** Funciona, pero añade un servicio que operar y proteger para un solo uso.
- **Bloquear solo por cuenta.** Un atacante podría dejar sin acceso a un usuario legítimo desde otra red.

## Consecuencias

- El límite se comparte entre procesos y un bloqueo en la base impide superarlo con intentos en paralelo.
- Un ataque repartido entre muchas IP puede evadirlo. Es un riesgo residual que el WAF previsto reduce, pero no elimina.
- **Pendiente antes de AWS:** la API ignora `X-Forwarded-For`, porque en local lo controla el cliente. Detrás del balanceador vería la IP de este y 20 fallos ajenos bloquearían a otros usuarios. Habrá que leer la IP original solo cuando la petición venga del balanceador.
