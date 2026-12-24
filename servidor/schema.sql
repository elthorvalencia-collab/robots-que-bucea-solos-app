-- Robots que Bucean Solos v1.4 — esquema Supabase (proyecto separado)
-- © 2026 Héctor Valencia. Pegar completo en Supabase > SQL Editor > Run.
--
-- LÍMITES HONESTOS:
-- * Esto PREPARA sincronización, ranking y avisos; no enciende nada solo.
-- * Sin datos personales: NO se guardan correos, teléfonos ni contraseñas.
--   El "id" es un código opaco generado en el teléfono (no identifica a
--   la persona). Quien conozca ese código podría escribir esa fila: por
--   eso aquí solo van puntos/favoritos/sellos, nunca datos sensibles.
-- * El ranking público expone solo nombre de juego, avatar y puntos.
-- * Push con la app cerrada NO funciona solo con esta tabla: requiere
--   llaves VAPID + una función programada que envíe (ver servidor/README.md).
-- * Pagos NO se guardan aquí: los cobra Mercado Pago (pagos/KIT-PAGOS.md).

create extension if not exists pgcrypto;

-- 1) Perfil sincronizado (una fila por instalación, id opaco)
create table if not exists public.robots_perfiles_sync (
  id          text primary key check (char_length(id) between 16 and 128),
  nombre      text check (nombre is null or char_length(nombre) <= 40),
  avatar      text check (avatar is null or char_length(avatar) <= 16),
  puntos      integer not null default 0 check (puntos between 0 and 10000000),
  favoritos   jsonb not null default '[]'::jsonb,
  sellos      jsonb not null default '[]'::jsonb,
  adoptados   jsonb not null default '[]'::jsonb,
  actualizado timestamptz not null default now()
);

-- 2) Ranking público: vista sin datos personales (solo juego)
create or replace view public.robots_ranking as
  select nombre, avatar, puntos, actualizado
  from public.robots_perfiles_sync
  where nombre is not null and puntos > 0
  order by puntos desc
  limit 100;

-- 3) Avisos push preparados (suscripciones del navegador)
create table if not exists public.robots_avisos_push (
  endpoint    text primary key check (char_length(endpoint) <= 1024),
  keys        jsonb not null,           -- p256dh/auth de la suscripción
  favoritos   jsonb not null default '[]'::jsonb,
  perfil_id   text references public.robots_perfiles_sync(id) on delete set null,
  actualizado timestamptz not null default now()
);

-- Seguridad por fila (RLS) activada en todo
alter table public.robots_perfiles_sync enable row level security;
alter table public.robots_avisos_push   enable row level security;

-- Políticas prudentes para anon (llave pública de la app):
-- Sin SELECT/INSERT/UPDATE/DELETE directos para anon: denegado por RLS.
-- La escritura va SOLO por funciones que reciben el id opaco y tocan
-- únicamente esa fila (quien no conoce el código no puede tocarla).
create or replace function public.robots_guardar_perfil(
  p_id text, p_nombre text, p_avatar text, p_puntos integer,
  p_favoritos jsonb, p_sellos jsonb, p_adoptados jsonb)
returns void language sql security definer set search_path = public as $$
  insert into public.robots_perfiles_sync
    (id, nombre, avatar, puntos, favoritos, sellos, adoptados, actualizado)
  values (p_id, left(p_nombre,40), left(p_avatar,16),
          greatest(0, least(p_puntos, 10000000)),
          coalesce(p_favoritos,'[]'::jsonb), coalesce(p_sellos,'[]'::jsonb),
          coalesce(p_adoptados,'[]'::jsonb), now())
  on conflict (id) do update set
    nombre=excluded.nombre, avatar=excluded.avatar, puntos=excluded.puntos,
    favoritos=excluded.favoritos, sellos=excluded.sellos,
    adoptados=excluded.adoptados, actualizado=now();
$$;

create or replace function public.robots_guardar_aviso(
  p_endpoint text, p_keys jsonb, p_favoritos jsonb, p_perfil_id text)
returns void language sql security definer set search_path = public as $$
  insert into public.robots_avisos_push (endpoint, keys, favoritos, perfil_id, actualizado)
  values (p_endpoint, p_keys, coalesce(p_favoritos,'[]'::jsonb),
          case when exists (select 1 from public.robots_perfiles_sync where id=p_perfil_id)
               then p_perfil_id else null end, now())
  on conflict (endpoint) do update set
    keys=excluded.keys, favoritos=excluded.favoritos,
    perfil_id=excluded.perfil_id, actualizado=now();
$$;

revoke all on public.robots_perfiles_sync, public.robots_avisos_push from anon, authenticated;
grant execute on function public.robots_guardar_perfil(text,text,text,integer,jsonb,jsonb,jsonb) to anon;
grant execute on function public.robots_guardar_aviso(text,jsonb,jsonb,text) to anon;
-- Ranking legible por todos (vista pública, sin datos personales)
grant select on public.robots_ranking to anon, authenticated;
-- El envío real de push lo hace una Edge Function con service_role
-- (secreta, solo en el servidor de Supabase, jamás en la app).
-- Limpieza de filas viejas: manual desde el panel o función programada.

-- Índices para ranking y limpieza
create index if not exists idx_robots_perfiles_puntos
  on public.robots_perfiles_sync (puntos desc);
create index if not exists idx_robots_perfiles_actualizado
  on public.robots_perfiles_sync (actualizado);
