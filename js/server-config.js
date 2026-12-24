// Robots que Bucean Solos v1.4 — configuración pública del servidor y pagos
// © 2026 Héctor Valencia. Todos los derechos reservados.
//
// REGLAS DE SEGURIDAD (no romper):
// - Aquí SOLO van valores PÚBLICOS: la URL de Supabase, la llave "anon"
//   (publishable) y los links públicos de pago de Mercado Pago.
// - JAMÁS pegues aquí la llave service_role, claves secretas, contraseñas,
//   CLABE, datos bancarios ni tokens privados. Esos nunca van en la app.
// - Vacío ("") = apagado honesto: la app sigue funcionando local, todo
//   gratis en prueba, sin fingir servidor ni cobros encendidos.
// - Servidor COMPARTIDO aprobado por Héctor (2026-12-24): tablas robots_*
//   dentro de su proyecto Supabase «consentidogs», reglas separadas (RLS),
//   sin tocar ConsentiDogs ni Aaron. Detalle: servidor/README.md
// - Links de pago a nombre de Héctor: pasos en pagos/KIT-PAGOS.md
window.RBS_SERVER = {
  supabaseUrl: "https://vweddychhwlahzvaeziw.supabase.co",      // ej. "https://xxxxxxxx.supabase.co" (público)
  supabaseAnonKey: "sb_publishable_C83NrGFHtGO40ve5fly8Iw_7I37UXb1",  // llave anon/publishable (pública, protegida por RLS)
  pagos: {
    vecino: "",   // Link de pago Mercado Pago $29 MXN/mes (público)
    familia: "",  // Link de pago Mercado Pago $49 MXN/mes (público)
    negocio: ""   // Link de pago Mercado Pago $149 MXN/mes (público)
  }
};
