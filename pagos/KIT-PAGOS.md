# Kit de pagos — Robots que Bucean Solos v1.4

© 2026 Héctor Valencia. Estado hoy: **preparado, sin cobrar**. Todo sigue
gratis en prueba. Ruta recomendada: **Mercado Pago, Link de pago /
suscripciones, a nombre de Héctor**. Sin datos bancarios en la app ni en
el chat, nunca.

Precios: Gratis / Vecino **$29** / Familia **$49** / Negocio-Escuela
**$149** MXN al mes.

## Comisiones verificadas (2026-12-24)

Fuente oficial: https://www.mercadopago.com.mx/herramientas-para-vender/link-de-pago
Link de pago con tarjeta, **+ IVA sobre la comisión**:

| Cuándo recibes | Comisión publicada |
|---|---|
| Al instante | 3.49% + $4 |
| A 7 días | 3.19% + $4 |
| A 30 días | 2.95% + $4 |

## Neto estimado por plan (comisión + 16% IVA sobre la comisión)

| Plan | Precio | Neto al instante | Neto a 7 días | Neto a 30 días |
|---|---|---|---|---|
| Vecino | $29 | **$23.19** | $23.29 | $23.37 |
| Familia | $49 | **$42.38** | $42.55 | $42.68 |
| Negocio-Escuela | $149 | **$138.33** | $138.85 | $139.26 |

Lectura honesta: el cargo fijo de $4 pega fuerte en el plan de $29
(se va ~20%). Aun así sirve para validar; si Vecino crece, conviene
empujar Familia o cobrar Vecino anual. Verifica la tarifa vigente en la
fuente antes de lanzar: Mercado Pago puede cambiarla.

## Pasos seguros (solo Héctor, en páginas oficiales)

1. Entra a https://www.mercadopago.com.mx y crea/usa tu cuenta **a tu
   nombre** con tu correo. La identidad (INE, RFC si lo pide) se captura
   **solo en esa página segura**, jamás por chat ni a Muse.
2. Registra tu cuenta/CLABE para retiros **solo dentro de Mercado Pago**.
   Nunca mandes CLABE, contraseñas ni códigos por chat.
3. En **Herramientas para vender → Link de pago** (o **Suscripciones** si
   quieres cobro mensual automático) crea 3 links:
   - «Robots que Bucean Solos — Vecino» $29 MXN
   - «Robots que Bucean Solos — Familia» $49 MXN
   - «Robots que Bucean Solos — Negocio-Escuela» $149 MXN
   Elige plazo de liberación (al instante / 7 / 30 días) según la tabla.
4. Copia cada link público y pégalo en `js/server-config.js`:
   `pagos.vecino`, `pagos.familia`, `pagos.negocio`.
   (O pásale a Muse solo los links públicos para que los pegue y suba.)
5. Haz una compra de prueba chica contigo mismo y confirma que el dinero
   llega a tu cuenta de Mercado Pago antes de anunciar cobros.

## Impuestos y facturación (aviso honesto)

- Cobrar de forma habitual en México genera obligaciones fiscales
  (declarar ingresos; según tu régimen, IVA/ISR y facturación CFDI cuando
  un negocio/escuela pida factura).
- Esto **no es asesoría fiscal definitiva**: antes de cobrar en serio,
  confirma tu régimen y obligaciones con un contador o en el SAT.
  Mercado Pago retiene/reporta según la ley; guarda tus comprobantes.
- Mientras todo siga «gratis en prueba», no hay cobro que declarar por
  esta app.

## Qué NO hacer

- No cobrar por transferencia a cuentas personales sin comprobante.
- No prometer reembolsos/descuentos que no estén definidos.
- No pegar llaves secretas de Mercado Pago en la app: solo links públicos.
