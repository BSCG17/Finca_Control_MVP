-- FINCA CONTROL 2.0 — MIGRACIÓN SEGURA
-- Ejecutar UNA sola vez en Supabase > SQL Editor, sobre el proyecto existente.
-- No borra ni recrea los datos de las tablas originales.

create extension if not exists pgcrypto;

-- 1) Campos nuevos compatibles con los registros actuales.
alter table public.expenses add column if not exists updated_by uuid;
alter table public.contributions add column if not exists updated_by uuid;
alter table public.workers add column if not exists updated_by uuid;
alter table public.inventory add column if not exists updated_by uuid;
alter table public.receipts add column if not exists updated_by uuid;
alter table public.sales add column if not exists updated_by uuid;
alter table public.harvests add column if not exists updated_by uuid;
alter table public.receipts add column if not exists storage_path text;
alter table public.receipts add column if not exists file_name text;

-- 2) Roles de aplicación. Todos los usuarios existentes siguen siendo socios
-- hasta que se asigne explícitamente el rol admin a una cuenta.
create table if not exists public.user_roles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null default 'partner' check (role in ('admin','partner')),
  created_at timestamptz not null default now()
);
alter table public.user_roles enable row level security;

create or replace function public.fc_is_admin()
returns boolean language sql stable security definer
set search_path = public
as $$
  select exists (
    select 1 from public.user_roles
    where user_id = auth.uid() and role = 'admin'
  );
$$;

drop policy if exists "read own role" on public.user_roles;
drop policy if exists "admin read roles" on public.user_roles;
drop policy if exists "admin manage roles" on public.user_roles;
create policy "read own role" on public.user_roles
for select to authenticated using (user_id = auth.uid() or public.fc_is_admin());
create policy "admin manage roles" on public.user_roles
for all to authenticated using (public.fc_is_admin()) with check (public.fc_is_admin());

-- 3) Participación económica acordada entre socios.
create table if not exists public.partner_shares (
  partner text primary key,
  share_percent numeric(6,3) not null check (share_percent >= 0 and share_percent <= 100),
  updated_by uuid,
  updated_at timestamptz not null default now()
);
alter table public.partner_shares enable row level security;
drop policy if exists "authenticated read partner shares" on public.partner_shares;
drop policy if exists "admin manage partner shares" on public.partner_shares;
create policy "authenticated read partner shares" on public.partner_shares
for select to authenticated using (true);
create policy "admin manage partner shares" on public.partner_shares
for all to authenticated using (public.fc_is_admin()) with check (public.fc_is_admin());

-- Superficie de la finca para los indicadores por hectárea.
create table if not exists public.farm_config (
  id integer primary key check (id=1),
  hectares numeric(10,2) not null default 4.0 check (hectares>0),
  updated_by uuid,
  updated_at timestamptz not null default now()
);
alter table public.farm_config enable row level security;
drop policy if exists "authenticated read farm config" on public.farm_config;
drop policy if exists "admin manage farm config" on public.farm_config;
create policy "authenticated read farm config" on public.farm_config
for select to authenticated using (true);
create policy "admin manage farm config" on public.farm_config
for all to authenticated using (public.fc_is_admin()) with check (public.fc_is_admin());

-- 4) Auditoría automática de INSERT, UPDATE y DELETE.
create table if not exists public.audit_log (
  id bigint generated always as identity primary key,
  table_name text not null,
  record_id text,
  operation text not null,
  actor uuid,
  changed_at timestamptz not null default now(),
  old_data jsonb,
  new_data jsonb
);
alter table public.audit_log enable row level security;
drop policy if exists "authenticated read audit" on public.audit_log;
create policy "authenticated read audit" on public.audit_log
for select to authenticated using (true);

create or replace function public.fc_audit_row()
returns trigger language plpgsql security definer
set search_path = public
as $$
declare
  oldj jsonb;
  newj jsonb;
  rid text;
begin
  if TG_OP = 'INSERT' then
    newj := to_jsonb(NEW);
    rid := newj->>'id';
  elsif TG_OP = 'UPDATE' then
    oldj := to_jsonb(OLD);
    newj := to_jsonb(NEW);
    rid := newj->>'id';
  else
    oldj := to_jsonb(OLD);
    rid := oldj->>'id';
  end if;

  insert into public.audit_log(table_name,record_id,operation,actor,old_data,new_data)
  values (TG_TABLE_NAME,rid,TG_OP,auth.uid(),oldj,newj);

  if TG_OP = 'DELETE' then return OLD; else return NEW; end if;
end;
$$;

do $$
declare t text;
begin
  foreach t in array array['expenses','contributions','workers','inventory','receipts','sales','harvests'] loop
    execute format('drop trigger if exists fc_audit_trigger on public.%I',t);
    execute format('create trigger fc_audit_trigger after insert or update or delete on public.%I for each row execute function public.fc_audit_row()',t);
  end loop;
end $$;

-- 5) Reglas: todos los socios autenticados pueden leer, insertar y editar.
-- Solo admin puede eliminar. Se sustituyen las políticas abiertas de borrado
-- de la primera versión para que la protección sea real en la base de datos.
do $$
declare t text;
begin
  foreach t in array array['expenses','contributions','workers','inventory','receipts','sales','harvests'] loop
    execute format('drop policy if exists "authenticated delete" on public.%I',t);
    execute format('drop policy if exists "admin delete" on public.%I',t);
    execute format('create policy "admin delete" on public.%I for delete to authenticated using (public.fc_is_admin())',t);
  end loop;
end $$;

-- 6) Almacenamiento privado para facturas y recibos.
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values ('finca-comprobantes','finca-comprobantes',false,10485760,
        array['application/pdf','image/jpeg','image/png','image/webp'])
on conflict (id) do update set public=false, file_size_limit=10485760,
allowed_mime_types=array['application/pdf','image/jpeg','image/png','image/webp'];

drop policy if exists "finca files read authenticated" on storage.objects;
drop policy if exists "finca files upload own folder" on storage.objects;
drop policy if exists "finca files delete admin" on storage.objects;
create policy "finca files read authenticated" on storage.objects
for select to authenticated using (bucket_id='finca-comprobantes');
create policy "finca files upload own folder" on storage.objects
for insert to authenticated with check (
  bucket_id='finca-comprobantes' and (storage.foldername(name))[1]=auth.uid()::text
);
create policy "finca files delete admin" on storage.objects
for delete to authenticated using (bucket_id='finca-comprobantes' and public.fc_is_admin());

-- 7) Asignar rol admin: primero busca el UUID de tu usuario en
-- Authentication > Users. Después ejecuta, sustituyendo el UUID:
-- insert into public.user_roles(user_id,role)
-- values ('UUID-DE-TU-USUARIO','admin')
-- on conflict (user_id) do update set role='admin';

-- Los otros tres usuarios no necesitan filas: la aplicación los considera partner.
