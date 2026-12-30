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

-- ================= v1.5: CUENTA DE PROPIETARIO =================
-- 👑 Solo Héctor Valencia. El PIN vive cifrado (bcrypt vía pgcrypto) en
-- robots_dueno, SIN acceso anon/authenticated directo. El reclamo es una
-- sola vez: en cuanto el dueño crea su PIN, el registro se cierra.
-- robots_configuracion guarda anuncio/patrocinador/planes (lectura
-- pública; escritura solo con el PIN del dueño verificado en servidor).
-- Nota: en Supabase pgcrypto vive en el esquema extensions; por eso las
-- funciones usan search_path = public, extensions para crypt/gen_salt.
create table if not exists public.robots_configuracion (
  clave text primary key check (char_length(clave) between 1 and 60),
  valor jsonb not null default '{}'::jsonb,
  actualizado timestamptz not null default now()
);
create table if not exists public.robots_dueno (
  id integer primary key check (id = 1),
  pin_hash text not null,
  creado timestamptz not null default now()
);
alter table public.robots_configuracion enable row level security;
alter table public.robots_dueno enable row level security;
revoke all on public.robots_dueno from anon, authenticated;
grant select on public.robots_configuracion to anon, authenticated;
create or replace function public.robots_estado_dueno()
returns boolean language sql security definer
set search_path = public, extensions as $$
  select exists (select 1 from public.robots_dueno where id = 1);
$$;
create or replace function public.robots_reclamar_dueno(p_pin text)
returns boolean language plpgsql security definer
set search_path = public, extensions as $$
begin
  if p_pin is null or char_length(p_pin) < 4 or char_length(p_pin) > 12 then return false; end if;
  if exists (select 1 from public.robots_dueno where id = 1) then return false; end if;
  insert into public.robots_dueno (id, pin_hash) values (1, crypt(p_pin, gen_salt('bf')));
  return true;
end;
$$;
create or replace function public.robots_verificar_dueno(p_pin text)
returns boolean language sql security definer
set search_path = public, extensions as $$
  select exists (select 1 from public.robots_dueno where id = 1 and pin_hash = crypt(p_pin, pin_hash));
$$;
create or replace function public.robots_guardar_config(p_pin text, p_clave text, p_valor jsonb)
returns boolean language plpgsql security definer
set search_path = public, extensions as $$
begin
  if not public.robots_verificar_dueno(p_pin) then return false; end if;
  insert into public.robots_configuracion (clave, valor, actualizado)
  values (left(p_clave,60), coalesce(p_valor,'{}'::jsonb), now())
  on conflict (clave) do update set valor = excluded.valor, actualizado = now();
  return true;
end;
$$;
create or replace function public.robots_cambiar_pin_dueno(p_pin text, p_nuevo text)
returns boolean language plpgsql security definer
set search_path = public, extensions as $$
begin
  if p_nuevo is null or char_length(p_nuevo) < 4 or char_length(p_nuevo) > 12 then return false; end if;
  if not public.robots_verificar_dueno(p_pin) then return false; end if;
  update public.robots_dueno set pin_hash = crypt(p_nuevo, gen_salt('bf')) where id = 1;
  return true;
end;
$$;
grant execute on function public.robots_estado_dueno() to anon;
grant execute on function public.robots_reclamar_dueno(text) to anon;
grant execute on function public.robots_verificar_dueno(text) to anon;
grant execute on function public.robots_guardar_config(text,text,jsonb) to anon;
grant execute on function public.robots_cambiar_pin_dueno(text,text) to anon;

-- ================= v1.8 REGALOS: códigos de regalo =================
-- 🎁 Orden de Héctor Valencia (2026-12-29): pases gratis para su familia.
-- Solo el dueño genera/lista/apaga (PIN verificado en servidor); el canje
-- es atómico (for update) para que un código no se reuse más de sus usos.
-- Sin acceso anon/authenticated directo a la tabla. Ya ejecutado y
-- verificado en el servidor compartido el 2026-12-29.
create table if not exists public.robots_codigos_regalo (
  codigo text primary key check (char_length(codigo) between 6 and 24),
  plan text not null check (plan in ('vecino','familia','negocio')),
  dias integer check (dias is null or dias between 1 and 3650),
  usos_max integer not null default 1 check (usos_max between 1 and 100),
  usos integer not null default 0 check (usos >= 0),
  nota text check (nota is null or char_length(nota) <= 80),
  activo boolean not null default true,
  creado timestamptz not null default now()
);
alter table public.robots_codigos_regalo enable row level security;
revoke all on public.robots_codigos_regalo from anon, authenticated;
create or replace function public.robots_generar_codigo(p_pin text, p_plan text, p_dias integer, p_usos integer, p_nota text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_codigo text;
begin
  if not public.robots_verificar_dueno(p_pin) then return null; end if;
  if p_plan not in ('vecino','familia','negocio') then return null; end if;
  loop
    v_codigo := 'HV-' || upper(substr(md5(random()::text || clock_timestamp()::text),1,4)) || '-' || upper(substr(md5(random()::text || clock_timestamp()::text),1,4));
    exit when not exists (select 1 from public.robots_codigos_regalo where codigo = v_codigo);
  end loop;
  insert into public.robots_codigos_regalo (codigo, plan, dias, usos_max, nota)
  values (v_codigo, p_plan, p_dias, greatest(1, least(coalesce(p_usos,1),100)), left(p_nota,80));
  return v_codigo;
end;
$$;
create or replace function public.robots_listar_codigos(p_pin text)
returns table(codigo text, plan text, dias integer, usos_max integer, usos integer, nota text, activo boolean, creado timestamptz)
language sql security definer set search_path = public, extensions as $$
  select c.codigo, c.plan, c.dias, c.usos_max, c.usos, c.nota, c.activo, c.creado
  from public.robots_codigos_regalo c
  where public.robots_verificar_dueno(p_pin)
  order by c.creado desc limit 100;
$$;
create or replace function public.robots_apagar_codigo(p_pin text, p_codigo text)
returns boolean language plpgsql security definer set search_path = public, extensions as $$
begin
  if not public.robots_verificar_dueno(p_pin) then return false; end if;
  update public.robots_codigos_regalo set activo = false where codigo = upper(trim(p_codigo));
  return found;
end;
$$;
create or replace function public.robots_canjear_codigo(p_codigo text)
returns table(plan text, dias integer, vence timestamptz)
language plpgsql security definer set search_path = public, extensions as $$
declare r record;
begin
  select * into r from public.robots_codigos_regalo
   where codigo = upper(trim(p_codigo)) and activo and usos < usos_max
   for update;
  if not found then return; end if;
  update public.robots_codigos_regalo set usos = usos + 1 where codigo = r.codigo;
  return query select r.plan, r.dias,
    case when r.dias is null then null else now() + make_interval(days => r.dias) end;
end;
$$;
grant execute on function public.robots_generar_codigo(text,text,integer,integer,text) to anon;
grant execute on function public.robots_listar_codigos(text) to anon;
grant execute on function public.robots_apagar_codigo(text,text) to anon;
grant execute on function public.robots_canjear_codigo(text) to anon;
