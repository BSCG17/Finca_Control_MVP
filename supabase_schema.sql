-- Finca Control: ejecutar completo en Supabase > SQL Editor.
-- Los usuarios se crean desde Authentication > Users. No se guardan contraseñas en estas tablas.

create extension if not exists pgcrypto;

create table if not exists public.expenses (
  id uuid primary key default gen_random_uuid(), spent_on date not null,
  category text not null, description text not null, supplier text,
  quantity numeric(14,2) default 0, unit text, unit_price numeric(14,2) default 0,
  total numeric(14,2) not null, paid_by text, notes text,
  created_by text, created_at timestamptz not null default now()
);
create table if not exists public.contributions (
  id uuid primary key default gen_random_uuid(), partner text not null,
  amount numeric(14,2) not null, contributed_on date not null,
  method text, reference text, notes text, created_by text, created_at timestamptz not null default now()
);
create table if not exists public.workers (
  id uuid primary key default gen_random_uuid(), worker text not null,
  work_date date not null, task text, days numeric(10,2) default 0,
  daily_rate numeric(14,2) default 0, total numeric(14,2) not null,
  status text, created_by text, created_at timestamptz not null default now()
);
create table if not exists public.inventory (
  id uuid primary key default gen_random_uuid(), product text not null,
  category text, quantity numeric(14,2) default 0, unit text,
  min_stock numeric(14,2) default 0, location text, notes text,
  created_by text, created_at timestamptz not null default now()
);
create table if not exists public.receipts (
  id uuid primary key default gen_random_uuid(), doc_date date not null,
  doc_type text, number text, amount numeric(14,2) default 0,
  related text, issuer text, notes text, created_by text, created_at timestamptz not null default now()
);
create table if not exists public.sales (
  id uuid primary key default gen_random_uuid(), sale_date date not null,
  buyer text, product text, quantity numeric(14,2) default 0,
  unit text, unit_price numeric(14,2) default 0, total numeric(14,2) not null,
  notes text, created_by text, created_at timestamptz not null default now()
);
create table if not exists public.harvests (
  id uuid primary key default gen_random_uuid(), harvest_date date not null,
  plot text, quality text, quantity numeric(14,2) not null,
  unit text, rejected numeric(14,2) default 0, notes text,
  created_by text, created_at timestamptz not null default now()
);

-- Habilitar RLS y permitir que cualquier usuario autenticado de este proyecto
-- consulte e inserte registros compartidos. El acceso a la app se controla con Auth.
do $$ declare t text; begin
  foreach t in array array['expenses','contributions','workers','inventory','receipts','sales','harvests'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists "authenticated read" on public.%I', t);
    execute format('drop policy if exists "authenticated insert" on public.%I', t);
    execute format('drop policy if exists "authenticated update" on public.%I', t);
    execute format('drop policy if exists "authenticated delete" on public.%I', t);
    execute format('create policy "authenticated read" on public.%I for select to authenticated using (true)', t);
    execute format('create policy "authenticated insert" on public.%I for insert to authenticated with check (true)', t);
    execute format('create policy "authenticated update" on public.%I for update to authenticated using (true) with check (true)', t);
    execute format('create policy "authenticated delete" on public.%I for delete to authenticated using (true)', t);
  end loop;
end $$;

-- Los registros se comparten entre los cuatro usuarios autenticados.
-- No expongas nunca la clave service_role en la aplicación.
