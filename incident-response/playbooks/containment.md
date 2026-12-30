# FS-04 · Contención desde T+02:00

Guía para un ejercicio de mesa. **No ejecutar el documento de corrido.** Los bloques son instrucciones para el equipo autorizado. Ninguna acción se ha realizado en AWS. Usar una sesión de respuesta independiente con MFA, dos operadores y registro del cambio. Si falta una precondición, detener la etapa y escalar al mando de incidente.

En los primeros cinco minutos, Seguridad abre un canal restringido, informa a Privacidad, congela despliegues y registra hora real UTC. Infraestructura preserva en paralelo las fuentes del [registro de custodia](../forensic/README.md). Si continúa el egreso, iniciar la cuarentena sin esperar la copia completa. No reiniciar ni terminar instancias. No asumir que el usuario inicial es svc-monitoring ni que la IP privada pertenece a la instancia de la alerta.

## Preparación

Bash con AWS CLI v2, jq, openssl y un directorio cifrado sin sincronización pública. El jefe de respuesta aporta IR_ACCOUNT y AWS_REGION tras cotejar los ARN originales. Configurar AWS_PROFILE con el rol de respuesta. Registrar cada resultado y error en el expediente. Ejecutar cada reversión por separado y con nueva autorización.

```bash
set -euo pipefail
umask 077
: "${AWS_PROFILE:?}" "${IR_ACCOUNT:?}" "${AWS_REGION:?}" "${CASE_ROOT:?}"
export AWS_DEFAULT_REGION="$AWS_REGION" AWS_PAGER=""
aws sts get-caller-identity
test "$(aws sts get-caller-identity --query Account --output text)" = "$IR_ACCOUNT"
U=svc-monitoring
I=i-0abc1234def56789
CASE="FS04-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir "$CASE_ROOT/$CASE"
cd "$CASE_ROOT/$CASE"
aws iam get-user --user-name "$U" > user.json
aws iam list-access-keys --user-name "$U" > keys.json
aws iam list-attached-user-policies --user-name "$U" > attached.json
aws iam list-user-policies --user-name "$U" > inline.json
aws iam list-groups-for-user --user-name "$U" > groups.json
if aws iam get-login-profile --user-name "$U" > login.json 2> login.err; then
  jq -e --arg u "$U" '.LoginProfile.UserName==$u' login.json
else
  grep -q 'NoSuchEntity' login.err || { cat login.err >&2; exit 1; }
fi
```

Si el perfil ya no existe, documentar NoSuchEntity y omitir únicamente su eliminación. Confirmar que las políticas temporales no preexisten. Confirmar la identidad original y los roles asumidos con CloudTrail en todas las regiones antes de ampliar el alcance.

## 1. Revocar el uso de credenciales de larga duración

IAM valida el inventario, identifica servicios dependientes y coordina un rol de reemplazo. Desactivar solo claves activas del usuario confirmado. No borrar las claves que sustentan la investigación.

```bash
jq -r '.AccessKeyMetadata[] | select(.Status=="Active") | .AccessKeyId' keys.json > active.ids
while IFS= read -r id; do
  aws iam update-access-key --user-name "$U" --access-key-id "$id" --status Inactive
done < active.ids
aws iam list-access-keys --user-name "$U" --query 'AccessKeyMetadata[].Status'
```

**Reversión.** Si la atribución fue errónea y la clave se probó íntegra, autorizar una sola clave original. Si hay exposición, sustituir la identidad por un rol de mínimo privilegio y mantener la clave inactiva.

```bash
: "${CLEAN_KEY_ID:?}"
grep -Fxq "$CLEAN_KEY_ID" active.ids
aws iam update-access-key --user-name "$U" --access-key-id "$CLEAN_KEY_ID" --status Active
```

## 2. Suspender al usuario IAM

IAM no ofrece un interruptor único de suspensión. Aplicar una denegación explícita, quitar el privilegio observado solo si consta en el inventario y retirar el perfil de consola indebido. Un servicio legítimo debe continuar a través del rol de reemplazo.

```bash
BLOCK="IRBlock-$CASE"
ADMIN=arn:aws:iam::aws:policy/AdministratorAccess
echo '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*"}]}' > block.json
aws iam put-user-policy --user-name "$U" --policy-name "$BLOCK" --policy-document file://block.json
if jq -e --arg arn "$ADMIN" 'any(.AttachedPolicies[]; .PolicyArn==$arn)' attached.json >/dev/null; then
  aws iam detach-user-policy --user-name "$U" --policy-arn "$ADMIN"
fi
if test -s login.json; then
  aws iam delete-login-profile --user-name "$U"
fi
aws iam get-user-policy --user-name "$U" --policy-name "$BLOCK"
aws iam list-attached-user-policies --user-name "$U"
```

Verificar ausencia del perfil con get-login-profile y respuesta NoSuchEntity. Distinguir errores de permisos. Vigilar eventos exitosos tras la propagación de políticas.

**Reversión.** Tras sanear las relaciones de confianza, validar permisos mínimos y mantener el corte de sesiones del paso 3, retirar solo la cuarentena. No reconstruir el perfil ni restaurar AdministratorAccess. La contraseña previa es irrecuperable.

```bash
aws iam delete-user-policy --user-name "$U" --policy-name "$BLOCK"
```

## 3. Invalidar permisos de sesiones previas

Tras bloquear nuevas emisiones por la vía comprometida, fijar una hora de corte UTC y registrarla. La denegación surte efecto sobre solicitudes firmadas con credenciales temporales anteriores al corte. No elimina los tokens. Las sesiones de roles asumidos son independientes de la identidad de origen.

```bash
CUT=$(date -u +%FT%TZ)
REVOKE="IRSessions-$CASE"
jq -n --arg t "$CUT" '{Version:"2012-10-17",Statement:[{Effect:"Deny",Action:"*",Resource:"*",Condition:{DateLessThanEquals:{"aws:TokenIssueTime":$t}}}]}' > cutoff.json
aws iam put-user-policy --user-name "$U" --policy-name "$REVOKE" --policy-document file://cutoff.json
aws iam get-user-policy --user-name "$U" --policy-name "$REVOKE"
```

Solo si se confirmó un rol afectado, coordinar primero el impacto sobre **todas** sus sesiones anteriores, cerrar la vía de emisión y asegurarse de que no sea el rol de respuesta. Repetir por cada rol confirmado y por las cuentas destino. Volver a fijar el corte si se detecta una nueva emisión durante la propagación.

```bash
: "${AFFECTED_ROLE:?}"
aws iam put-role-policy --role-name "$AFFECTED_ROLE" --policy-name "$REVOKE" --policy-document file://cutoff.json
aws iam get-role-policy --role-name "$AFFECTED_ROLE" --policy-name "$REVOKE"
```

**Reversión.** Retirar los cortes únicamente después de la expiración máxima de las sesiones afectadas y revisión de CloudTrail. Hacerlo antes puede devolver acceso a sesiones vivas. Omitir la orden del rol si no se aplicó.

```bash
aws iam delete-user-policy --user-name "$U" --policy-name "$REVOKE"
aws iam delete-role-policy --role-name "${AFFECTED_ROLE:?}" --policy-name "$REVOKE"
```

## 4. Aislar la instancia

Redes coteja instancia, ENI, VPC, región e historial de IP. QSG debe ser un grupo de cuarentena precreado en la misma VPC, sin entradas ni salidas, incluida la salida predeterminada. Confirmar que las interfaces sean modificables, que el reemplazo automático esté controlado y que se mantenga acceso forense fuera de banda.

```bash
: "${QSG:?}"
aws ec2 describe-network-interfaces --filters "Name=attachment.instance-id,Values=$I" > eni.json
aws ec2 describe-security-groups --group-ids "$QSG" > quarantine.json
jq -e '.SecurityGroups | length==1 and (.[0] | .IpPermissions==[] and .IpPermissionsEgress==[])' quarantine.json
VPC=$(jq -r '.SecurityGroups[0].VpcId' quarantine.json)
jq -e --arg v "$VPC" '.NetworkInterfaces | length>0 and all(.[]; .VpcId==$v and .RequesterManaged==false)' eni.json
jq -r '.NetworkInterfaces[].NetworkInterfaceId' eni.json > eni.ids
: > changed.ids
while IFS= read -r eni; do
  aws ec2 modify-network-interface-attribute --network-interface-id "$eni" --groups "$QSG"
  echo "$eni" >> changed.ids
  aws ec2 describe-network-interfaces --network-interface-ids "$eni" --query 'NetworkInterfaces[].Groups'
done < eni.ids
```

Exigir que solo aparezca QSG. Comprobar cese de egreso en Flow Logs. Las conexiones con seguimiento pueden persistir y el SG no filtra AmazonProvidedDNS. Si persiste actividad, escalar bloqueo en el firewall de salida y DNS Firewall con control de impacto. Confirmar por separado el activo asociado a 10.0.2.45. Congelar la revisión ECS sospechosa y comprobar si alguna tarea la ejecutó.

**Reversión.** Priorizar reemplazo desde imagen confiable. Solo para una instancia declarada limpia, revisar y recuperar los grupos de cada ENI desde la copia anterior. Si hubo cambios parciales, restaurar exclusivamente las interfaces afectadas.

```bash
while IFS= read -r eni; do
  aws ec2 describe-network-interfaces --network-interface-ids "$eni" | jq -e --arg q "$QSG" '[.NetworkInterfaces[].Groups[].GroupId]==[$q]'
  saved=$(jq -r --arg e "$eni" '.NetworkInterfaces[] | select(.NetworkInterfaceId==$e) | .Groups[].GroupId' eni.json)
  test -n "$saved"
  groups=()
  while IFS= read -r sg; do groups+=("$sg"); done <<< "$saved"
  aws ec2 modify-network-interface-attribute --network-interface-id "$eni" --groups "${groups[@]}"
done < changed.ids
```

## 5. Preservar discos y registros

Forense empieza en paralelo con la contención. Usar la identificación confirmada, registrar cambios y mantener las claves KMS de origen disponibles. Las instantáneas son consistentes ante caída, sin memoria, almacenamiento efímero ni garantía de consistencia transaccional.

```bash
aws ec2 create-snapshots --instance-specification "InstanceId=$I,ExcludeBootVolume=false" \
  --description "$CASE" --tag-specifications "ResourceType=snapshot,Tags=[{Key=Case,Value=$CASE}]" > snapshots.json
jq -e '.Snapshots | length>0' snapshots.json
jq -r '.Snapshots[].SnapshotId' snapshots.json > snapshot.ids
while IFS= read -r snap; do
  aws ec2 wait snapshot-completed --snapshot-ids "$snap"
  aws ec2 describe-snapshots --snapshot-ids "$snap" > "$snap.json"
done < snapshot.ids
```

Comparar volúmenes y snapshots, exigir estado completed. Si el waiter agota el plazo, volver a consultar el ID existente. Copiar a la cuenta forense según las políticas KMS y restringir la eliminación. El bloqueo S3 del siguiente paso protege los archivos del expediente, no los volúmenes EBS.

Para un objeto original de CloudTrail, Flow Logs u otro registro ya exportado a S3, fijar una versión de origen. Repetir con nombres únicos para todos los objetos del intervalo incluyendo los digest. EVIDENCE_BUCKET pertenece a la cuenta forense y requiere versionado y Object Lock. FORENSIC_KMS es el ARN de su clave. RETAIN_UNTIL es una fecha UTC futura autorizada por Jurídica. No usar PII en nombres de objeto. Para objetos sin versionado registrar el estado y metadatos originales, omitir la opción de versión de origen y documentar esa limitación.

```bash
: "${SOURCE_BUCKET:?}" "${SOURCE_KEY:?}" "${SOURCE_VERSION:?}" "${ITEM:?}"
: "${EVIDENCE_BUCKET:?}" "${FORENSIC_KMS:?}" "${RETAIN_UNTIL:?}" "${FORENSIC_ACCOUNT:?}"
[[ "$ITEM" =~ ^[A-Za-z0-9_-]+$ ]]
mkdir "$ITEM"
aws s3api get-bucket-versioning --bucket "$EVIDENCE_BUCKET" --expected-bucket-owner "$FORENSIC_ACCOUNT" | jq -e '.Status=="Enabled"'
aws s3api get-object-lock-configuration --bucket "$EVIDENCE_BUCKET" --expected-bucket-owner "$FORENSIC_ACCOUNT" | jq -e '.ObjectLockConfiguration.ObjectLockEnabled=="Enabled"'
aws s3api get-object --bucket "$SOURCE_BUCKET" --key "$SOURCE_KEY" --version-id "$SOURCE_VERSION" "$ITEM/original" > "$ITEM/source.json"
SUM=$(openssl dgst -sha256 -binary "$ITEM/original" | openssl base64 -A)
DEST="$CASE/$ITEM"
aws s3api put-object --bucket "$EVIDENCE_BUCKET" --expected-bucket-owner "$FORENSIC_ACCOUNT" \
  --key "$DEST" --body "$ITEM/original" --checksum-algorithm SHA256 --checksum-sha256 "$SUM" \
  --server-side-encryption aws:kms --ssekms-key-id "$FORENSIC_KMS" \
  --object-lock-mode COMPLIANCE --object-lock-retain-until-date "$RETAIN_UNTIL" > "$ITEM/receipt.json"
VERSION=$(jq -er '.VersionId' "$ITEM/receipt.json")
aws s3api head-object --bucket "$EVIDENCE_BUCKET" --key "$DEST" --version-id "$VERSION" \
  --checksum-mode ENABLED > "$ITEM/verified.json"
jq -e --arg sum "$SUM" '.ChecksumSHA256==$sum and .ObjectLockMode=="COMPLIANCE"' "$ITEM/verified.json"
```

Verificar también fecha de retención exacta y ARN de cifrado en verified.json. Registrar el identificador de versión, no solo la clave. Este procedimiento usa una carga simple por archivo pequeño. Derivar archivos superiores a 5 GB al flujo multipart auditado de Forense.

**Reversión.** En COMPLIANCE no es posible borrar la versión protegida ni acortar su retención durante el período. Si se archivó un objeto incorrecto, restringir acceso, añadir una rectificación en una versión separada y conservar la cadena. No borrar instantáneas antes de autorización de custodia. Revertir las autorizaciones temporales y entregar al custodio.

## Referencias operativas

[AWS IAM y revocación de sesiones](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html) · [Aislamiento EC2](https://docs.aws.amazon.com/guardduty/latest/ug/compromised-ec2.html) · [Instantáneas EBS](https://docs.aws.amazon.com/cli/latest/reference/ec2/create-snapshots.html) · [Carga S3](https://docs.aws.amazon.com/cli/latest/reference/s3api/put-object.html) · [Retención de versiones](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html).
