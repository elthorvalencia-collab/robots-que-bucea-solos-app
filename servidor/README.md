# Servidor — Robots que Bucean Solos v1.8

© 2026 Héctor Valencia. Estado hoy: **encendido compartido** (2026-12-24,
aprobado por Héctor): tablas `robots_*` con reglas separadas dentro de su
servidor Supabase existente, sin tocar las tablas de las otras apps. Todo
gratis en prueba. Avisos con la app cerrada: aún NO encendidos.

## Pasos exactos en el navegador (los hace Héctor, ~10 min)

1. Entra a https://supabase.com y toca **Start your project / Sign in**
   con tu correo (el tuyo, a tu nombre). Si pide verificar, hazlo en esa
   página segura; nunca pases tu contraseña por chat.
2. **New project**:
   - Name: `robots-que-bucea-solos`
   - Database password: genera una fuerte y guárdala tú (no va en la app
     ni en el chat).
   - Region: la más cercana (ej. East US / South America si aparece).
   - Plan: **Free**.
3. Espera a que el proyecto termine de crearse (1–2 min).
4. Menú izquierdo **SQL Editor** → **New query** → pega TODO el contenido
   de `servidor/schema.sql` → **Run**. Debe decir *Success*.
5. Menú **Project Settings → API** (o **Data API**):
   - Copia **Project URL** → pégala en `js/server-config.js` en
     `supabaseUrl`.
   - Copia la llave **anon / publishable** → pégala en `supabaseAnonKey`.
   - ⚠️ La llave **service_role NUNCA** se pega en la app ni se comparte:
     es secreta y solo vive en el panel de Supabase.
6. Guarda, sube el cambio (o pídele a Muse que lo suba ya con los valores
   públicos pegados) y recarga la app: ahí se enciende la sincronización.

## Qué queda encendido / qué no

| Función | Al pegar URL + anon key |
|---|---|
| Sincronizar perfil (puntos, favoritos, sellos, adoptados) | ✅ Encendido (tabla `robots_perfiles_sync`) |
| Ranking público (nombre de juego, avatar, puntos) | ✅ Encendido (vista `robots_ranking`) |
| Avisos con la app abierta | ✅ Como hoy (local) |
| Push con la app **cerrada** | ❌ Requiere pasos extra abajo |
| Cobros | ❌ Eso es Mercado Pago: ver `pagos/KIT-PAGOS.md` |
| Google / Facebook | Google encendido; Facebook sigue en registro (aparte) |

## Push con app cerrada (paso extra, cuando quieras)

1. Generar llaves **VAPID** (par pública/privada). La pública va en la app;
   la privada SOLO en Supabase (Edge Functions → Secrets).
2. Crear una **Edge Function** `enviar-avisos` que lea `robots_avisos_push`,
   revise qué robots favoritos reportaron y envíe el push firmado VAPID.
3. Programarla con **pg_cron** / Scheduled Functions (ej. cada hora).
4. Probar con un teléfono real: suscribirse, cerrar la app, forzar envío.
Honesto: sin estos 4 pasos, prometer «te aviso aunque cierres la app»
sería mentira; por eso la tabla `robots_avisos_push` solo queda preparada.

## Costos

- **Plan Free de Supabase**: $0. Incluye base de datos pequeña (500 MB),
  miles de filas de sobra para perfiles/ranking y pausa automática si el
  proyecto pasa ~1 semana sin uso (se reactiva desde el panel, gratis).
- **Cuándo costaría**: si crece mucho (base >500 MB, mucho tráfico o
  quieres que nunca se pause), el plan Pro ronda **$25 USD/mes**. Para
  empezar y validar, el gratuito basta; no pagues antes de tener usuarios.
- Revisa siempre el precio vigente en supabase.com/pricing antes de pagar.

## v1.5: cuenta de propietario 👑

- Tablas nuevas: `robots_configuracion` (anuncio, patrocinador y precios
  de planes; lectura pública) y `robots_dueno` (PIN del dueño cifrado
  con bcrypt, **sin acceso público directo**).
- RPCs: `robots_estado_dueno`, `robots_reclamar_dueno` (una sola vez;
  al crear el PIN el registro se cierra), `robots_verificar_dueno`,
  `robots_guardar_config` y `robots_cambiar_pin_dueno`. Todas
  `security definer` con `search_path = public, extensions` (pgcrypto
  vive en `extensions` en Supabase).
- El PIN nunca se guarda escrito en el celular: solo en memoria mientras
  la sesión del dueño está abierta. Sin datos bancarios en la app.
- El reclamo lo hace Héctor en su celular (botón «👑 Soy el dueño»);
  nadie más debe tocarlo antes.

## v1.8 REGALOS: códigos de regalo 🎁

- Tabla `robots_codigos_regalo` (código `HV-XXXX-XXXX`, plan
  vecino/familia/negocio, días —`null` = sin vencimiento—, usos máximos,
  usos, nota de para quién es, activo, creado) con RLS y **sin acceso
  público directo**. Ejecutada y verificada en el servidor compartido
  el 2026-12-29, sin tocar tablas de otras apps.
- RPCs: `robots_generar_codigo` / `robots_listar_codigos` /
  `robots_apagar_codigo` (solo con el PIN del dueño verificado en
  servidor) y `robots_canjear_codigo` (atómico con `for update`: un
  código no se reusa más de sus usos; devuelve plan, días y vencimiento).
- En la app: el dueño genera en su panel 👑 (plan, duración
  30 días/6 meses/1 año/sin vencimiento, usos y nota), copia o manda por
  WhatsApp con mensaje listo, ve la lista y apaga códigos. La familia
  canjea en Mi perfil → «🎁 Tengo un código de regalo» y el plan queda
  gratis guardado en su perfil con su vencimiento. Todo sigue gratis en
  prueba; sin datos bancarios.
