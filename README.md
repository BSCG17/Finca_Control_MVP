# Finca Control 2.0 — actualización sobre la versión 1.0

Esta versión amplía el proyecto recibido. Está pensada para desplegarse sobre la aplicación Streamlit y el proyecto Supabase que ya existen.

## Novedades
- Edición de registros desde una pantalla común de gestión.
- Eliminación protegida: solo el usuario con rol `admin` puede borrar.
- Auditoría automática en PostgreSQL de inserciones, cambios y eliminaciones.
- Exportación Excel de gastos, informes y respaldo general.
- Adjuntos PDF/JPG/PNG/WebP en un bucket privado de Supabase Storage; enlaces temporales de 5 minutos.
- Balance por socio con porcentajes configurables (por defecto 25 % cada uno).
- Cálculo de coste por hectárea y coste por kg cosechado cuando la cosecha se registra en kg o toneladas.
- Informes mensuales y anuales.
- Control de acceso en base de datos, no solo en la interfaz.
- Renovación correcta de sesión usando access token y refresh token.

## MUY IMPORTANTE: conservar la base de datos existente
No vuelvas a ejecutar `supabase_schema.sql` para recrear la base de datos. Para actualizar la base existente, ejecuta solamente `migration_v2.sql` en Supabase → SQL Editor. La migración usa `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` y crea tablas nuevas; no elimina las tablas ni los registros originales.

Antes de tocar la base de datos de producción, haz una copia de seguridad desde Supabase.

## 1. Aplicar la migración
1. Entra en el proyecto Supabase que usa tu aplicación actual.
2. Abre SQL Editor → New query.
3. Copia y ejecuta todo `migration_v2.sql`.
4. Si termina sin errores, las tablas existentes quedan ampliadas y se crean `user_roles`, `partner_shares`, `farm_config` y `audit_log`.
5. El bucket privado `finca-comprobantes` y sus políticas también se crean mediante el SQL.

### Asignar el primer administrador
1. En Supabase → Authentication → Users, localiza tu usuario.
2. Copia su UUID (User UID).
3. Al final de `migration_v2.sql` hay una instrucción comentada. Ejecuta esta consulta sustituyendo el UUID:

```sql
insert into public.user_roles(user_id, role)
values ('PEGA-AQUI-EL-UUID-DE-TU-USUARIO', 'admin')
on conflict (user_id) do update set role='admin';
```

Los otros tres usuarios serán socios normales automáticamente. El administrador puede configurar los cuatro nombres y porcentajes en el menú Administración. Los porcentajes deben sumar 100 %.

## 2. Publicar el código actualizado
La app actual está conectada a un repositorio GitHub. Para actualizarla:
1. Descarga y descomprime este ZIP.
2. Sustituye en tu repositorio los archivos del proyecto por los de la carpeta `finca_control` (incluye `app.py` y `requirements.txt`).
3. Añade `migration_v2.sql` al repositorio para conservar el historial del proyecto, aunque no se ejecuta desde Streamlit.
4. Haz Commit y Push a GitHub.
5. Streamlit Community Cloud detectará el cambio y volverá a desplegar la aplicación.

No sobrescribas ni publiques `.streamlit/secrets.toml`. Conserva los Secrets actuales de Streamlit Cloud: `SUPABASE_URL` y `SUPABASE_ANON_KEY`. No uses nunca `service_role` en la app.

## 3. Cómo funcionan los balances
El cálculo usa:
- Aportaciones de dinero registradas en el módulo Aportaciones.
- Gastos pagados directamente por cada socio (campo “Pagado por”).
- Porcentaje de participación que se acuerde en Administración.
- Coste total registrado (gastos + jornales).

El saldo se calcula como aportaciones + gastos pagados directamente − parte proporcional del coste. Un saldo positivo indica que el socio ha cubierto más que su parte estimada; uno negativo indica una aportación pendiente estimada. Es una herramienta de control interno, no una determinación de deuda legal.

**Evitar duplicidades:** si un jornal ya se registra en Trabajadores y jornales, no lo vuelvas a introducir como gasto de mano de obra, porque se duplicaría el coste.

Los porcentajes se inician en 25 % cada uno solo como valor inicial. Deben sustituirse por los porcentajes reales acordados si no son iguales.

## 4. Coste por hectárea y por kg
- El administrador configura la superficie real de la finca en Administración. El valor inicial es 4 ha, dentro del rango de 3–5 indicado.
- Coste por hectárea = (gastos + jornales del periodo) / hectáreas configuradas.
- Coste por kg = (gastos + jornales del periodo) / kg cosechados.
- La app convierte toneladas a kg. No convierte racimos o cajas a kg sin un peso real.

## 5. Documentos
Los archivos se guardan en un bucket privado. La aplicación genera enlaces firmados que caducan a los 5 minutos. Límite configurado: 10 MB por archivo. Tipos admitidos: PDF, JPG, PNG y WebP.

## 6. Roles y permisos
- Socio autenticado: consultar, registrar y editar.
- Administrador: además puede eliminar, configurar porcentajes y superficie, y gestionar respaldos desde la app.
- La auditoría conserva el evento y los datos anteriores/nuevos aunque el registro principal se elimine.

## 7. Verificación después de publicar
Haz estas pruebas con registros de prueba:
1. Entra como administrador y confirma que aparece Administración.
2. Configura los cuatro nombres y porcentajes (suma 100).
3. Registra un gasto, edítalo y comprueba el evento en Auditoría.
4. Comprueba que un socio normal no ve la opción de eliminar.
5. Sube una imagen/PDF y abre el enlace temporal.
6. Descarga un Excel.
7. Registra cosecha en kg y verifica coste/kg.

## Límites conocidos de esta versión
- La actualización de datos sigue siendo por consulta automática cada 5 segundos, no WebSocket.
- La edición general usa una tabla editable; revisa importes y fechas antes de guardar.
- Los saldos de socios dependen de que el campo “Pagado por” coincida exactamente con el nombre configurado en Administración.
- No es software contable certificado. Mantén copias de seguridad y revisa los movimientos con los socios.
