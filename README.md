# Finca Control — primera versión

Aplicación web en Python para gestionar una plantación de plátano de 3–5 hectáreas, en COP, compartida por cuatro socios.

## Incluye
- Dashboard de gastos, aportaciones, ventas y resumen.
- Gastos y compras.
- Aportaciones variables por socio.
- Trabajadores y jornales.
- Inventario con aviso de stock bajo.
- Registro de facturas/recibos (referencia; todavía no adjunta archivos).
- Ingresos y ventas.
- Producción y cosecha.
- Inicio de sesión individual con Supabase Auth.
- Datos compartidos en PostgreSQL con políticas RLS para usuarios autenticados.
- Actualización automática de la pantalla cada 5 segundos.

## 1. Crear la base de datos
1. Crea un proyecto en https://supabase.com
2. Abre SQL Editor.
3. Copia y ejecuta todo el contenido de `supabase_schema.sql`.
4. En Project Settings → API, copia Project URL y la clave `anon`/publishable. **Nunca uses `service_role` en esta aplicación.**

## 2. Crear los cuatro usuarios
En Supabase → Authentication → Users → Add user, crea cuatro usuarios con correo y contraseña individuales. Puedes usar los correos de los cuatro socios. No compartáis una misma cuenta.

## 3. Configurar secretos
En la carpeta del proyecto crea `.streamlit/secrets.toml` con:

```toml
SUPABASE_URL = "https://TU-PROYECTO.supabase.co"
SUPABASE_ANON_KEY = "TU_CLAVE_ANON_O_PUBLISHABLE"
```

No subas `secrets.toml` a GitHub. El archivo `.gitignore` ya lo excluye.

## 4. Ejecutar localmente
En Windows, abre CMD dentro de esta carpeta:

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Se abrirá la aplicación en `http://localhost:8501`. Para que tus socios accedan desde Internet, debes desplegarla en un hosting.

## 5. Publicar en Internet con Streamlit Community Cloud
1. Sube el proyecto a un repositorio privado de GitHub.
2. En https://share.streamlit.io conecta GitHub y elige `app.py`.
3. En Advanced settings / Secrets pega el contenido de `secrets.toml`.
4. Despliega y comparte la URL `https://....streamlit.app` con los socios.

El servicio de hosting debe permanecer activo para que la aplicación esté disponible. Revisa las condiciones y límites vigentes del plan elegido antes de usarlo para datos importantes.

## Sincronización
Los cuatro usuarios escriben en la misma base de datos de Supabase. La app vuelve a consultar los datos cada 5 segundos, por lo que los cambios aparecen automáticamente en las otras sesiones. No es sincronización instantánea por WebSocket, pero es suficiente para una primera versión sencilla.

## Importante antes de usar con dinero real
- Esta es una primera versión funcional/MVP, no un sistema contable certificado.
- Todos los usuarios autenticados pueden leer, insertar, editar y borrar datos por las políticas iniciales. La interfaz no implementa todavía botones de edición/borrado ni roles diferenciados.
- Haz copias de seguridad y verifica importes, fechas y registros.
- Los comprobantes todavía se registran por referencia; para subir fotos/PDF se debe configurar Supabase Storage con bucket privado y políticas.
- Para un uso financiero serio, conviene añadir auditoría, edición/borrado con confirmación, exportación Excel/CSV, backups y permisos por rol.

## Estructura
- `app.py`: interfaz y lógica Python.
- `supabase_schema.sql`: tablas y seguridad de base de datos.
- `requirements.txt`: dependencias.
- `.streamlit/secrets.toml.example`: ejemplo de configuración.
