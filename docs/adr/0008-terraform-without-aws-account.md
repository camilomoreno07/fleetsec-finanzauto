# ADR 0008: Validar Terraform sin una cuenta de AWS

- Estado: aceptada
- Fecha: 2026-12-29, implementada en los PR [#13](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/13) y [#29](https://github.com/camilomoreno07/fleetsec-finanzauto/pull/29)

## Contexto

El mínimo exigido es un `terraform plan` sin errores y no se requiere una cuenta real. El proveedor de AWS necesita responder algunas consultas para calcular el plan.

## Decisión

Combinar tres comprobaciones locales: `terraform test` con un proveedor simulado, `terraform plan` contra AWS Emulator en Docker y Checkov. El [script del plan](../../infrastructure/environments/local/plan.sh) usa credenciales temporales y nunca ejecuta `apply`.

## Alternativas

- **Una cuenta real.** Daría evidencia más fuerte, pero tiene costo y exige proteger credenciales. El enunciado no la pide.
- **Solo el proveedor simulado.** Sirve para probar reglas del módulo, pero no recorre el plan completo.

## Consecuencias

- Cualquiera puede repetir la validación sin credenciales de AWS.
- El plan demuestra coherencia, no funcionamiento. No comprueba la entrega de alertas, el puntaje de Security Hub ni que AWS acepte los recursos.
- El módulo no crea el servicio de ECS. Lo que falta para desplegar está en el [README](../../README.md#arquitectura-actual-y-objetivo).
