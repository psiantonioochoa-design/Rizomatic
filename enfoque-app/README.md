# Enfoque

Organizador diario pensado para TDAH. Es una app web (PWA) que se instala en tu
iPhone como una app nativa: sin App Store, sin fricción, funciona sin conexión
y todos tus datos se quedan solo en tu teléfono.

## Por qué está diseñada así

- **Captura rápida ("Suéltalo aquí")**: en cuanto se te ocurre algo lo escribes
  y desaparece de tu cabeza. Cero pasos intermedios.
- **Una sola cosa a la vez**: la tarjeta "Ahora mismo" te obliga a elegir una
  única tarea en la que enfocarte, en vez de ver una lista infinita que abruma.
- **Desglose en pasos**: cualquier tarea se puede partir en subtareas
  pequeñas, para que lo grande deje de dar pereza/ansiedad.
- **Temporizador de enfoque (Pomodoro)**: sesiones cortas de 25/15 min con
  descansos de 5, vinculadas a la tarea activa.
- **Hábitos con racha**: refuerzo visual inmediato (🔥 racha) para rutinas
  diarias, sin listas largas ni configuración compleja.
- **Sonido + vibración al completar**: la app confirma cada logro al momento,
  el pequeño empujón de dopamina que ayuda a seguir.
- **Todo en local**: no necesita cuenta ni internet. Tus datos no salen del
  teléfono. Puedes exportar/importar una copia de seguridad en JSON desde
  "Yo → Datos".

## Instalar en iPhone (2 minutos)

Necesitas alojar estos archivos en algún sitio accesible por HTTPS (GitHub
Pages es gratis y perfecto para esto). Una vez publicada:

1. Abre la URL de la app en **Safari** en tu iPhone (tiene que ser Safari,
   no Chrome, para que "Añadir a pantalla de inicio" funcione bien).
2. Toca el botón de compartir (el cuadrado con la flecha hacia arriba).
3. Elige **"Añadir a pantalla de inicio"**.
4. Ábrela desde el ícono que aparece en tu pantalla — se abre a pantalla
   completa, como una app normal, con su propio ícono.

### Publicar gratis con GitHub Pages

Desde la configuración del repositorio (`Settings → Pages`), selecciona la
rama `claude/app-organizadora-tdah-aurra7` (o `main` tras hacer merge) y la
carpeta `/enfoque-app` como origen. GitHub te dará una URL tipo
`https://usuario.github.io/Rizomatic/enfoque-app/`. Esa es la URL que abres
en el iPhone.

### Probar en local primero

```bash
cd enfoque-app
npx http-server -p 8080
```

Y abre `http://localhost:8080` en el navegador de tu computadora.

## Estructura

```
enfoque-app/
  index.html          # las 5 pantallas (Hoy, Tareas, Enfoque, Hábitos, Yo)
  css/styles.css       # estilos, modo oscuro/claro, diseño para iPhone
  js/app.js            # toda la lógica, guarda en localStorage
  manifest.webmanifest  # metadata de la PWA
  sw.js                # service worker (funciona sin conexión)
  icons/               # íconos de la app
```

No usa frameworks ni build step: es HTML/CSS/JS puro, fácil de modificar.
