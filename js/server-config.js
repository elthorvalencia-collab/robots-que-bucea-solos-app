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
// - Proyecto Supabase SEPARADO «robots-que-bucea-solos» (no reusar llaves
//   de ConsentiDogs ni de VIVE TAMAULIPAS RP). Pasos: servidor/README.md
// - Links de pago a nombre de Héctor: pasos en pagos/KIT-PAGOS.md
window.RBS_SERVER = {
  supabaseUrl: "",      // ej. "https://xxxxxxxx.supabase.co" (público)
  supabaseAnonKey: "",  // llave anon/publishable (pública, protegida por RLS)
  pagos: {
    vecino: "",   // Link de pago Mercado Pago $29 MXN/mes (público)
    familia: "",  // Link de pago Mercado Pago $49 MXN/mes (público)
    negocio: ""   // Link de pago Mercado Pago $149 MXN/mes (público)
  }
};
