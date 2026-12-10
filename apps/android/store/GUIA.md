# Publicar en Google Play, paso a paso

Todo lo que hay que subir y contestar en [Play Console](https://play.google.com/console). Los requisitos se miraron en
las páginas de Google el 2026-12-10; si un formulario pregunta otra cosa, manda el formulario.

> **Owner:** maintainer · **Last reviewed:** 2026-12-10

## Antes de empezar

1. **Elegir el nombre.** Google no admite «free» ni «gratis» en el nombre de la app ni en el del desarrollador. La
   ficha lleva «Inglés pieza a pieza» como propuesta. Se cambia en `es-ES/title.txt`.
2. **Decidir si el identificador se queda.** `com.kalexnolasco.freeenglish` no se puede cambiar nunca después de subirlo.
3. **Publicar la política de privacidad.** Google pide una dirección pública. Al subir el repositorio a GitHub queda en
   `https://github.com/kalexnolasco/free-english/blob/main/PRIVACY.md`.
4. **Copia de la clave de firma** en el gestor de contraseñas (ver [README](../README.md#signing-key)).
5. **12 personas con Android y cuenta de Google.** Una cuenta personal nueva tiene que hacer una prueba cerrada con al
   menos 12 personas apuntadas durante 14 días seguidos antes de poder publicar para todos.

## 1. La cuenta

- Cuenta **personal**. Cuesta 25 dólares, una sola vez. No valen tarjetas prepago.
- Google verifica la identidad, el teléfono y que tienes un móvil Android (con la app Play Console).
- **Lo que verá todo el mundo:** tu nombre legal, tu país y el correo de contacto. Si algún día cobras por la app,
  también tu dirección completa. Mejor un correo solo para esto.
- **¿Eres comerciante («trader»)?** Lo preguntan por una ley europea. Es una declaración legal tuya: depende de si
  actúas por negocio. Si vas a vender el plan premium, la respuesta puede cambiar.

## 2. Crear la app

| Campo | Respuesta |
|---|---|
| Nombre | el de `es-ES/title.txt` |
| Idioma predeterminado | Español (España), es-ES |
| Aplicación o juego | Aplicación |
| Gratis o de pago | Gratis (una app gratis no se puede pasar a de pago después) |

## 3. La ficha

| Campo | Fichero de `es-ES/` |
|---|---|
| Nombre (30 letras) | `title.txt` |
| Descripción breve (80) | `short_description.txt` |
| Descripción completa (4000) | `full_description.txt` |
| Icono 512 × 512 | `images/icon.png` |
| Gráfico de funciones 1024 × 500 | `images/featureGraphic.png` |
| Capturas de teléfono | `images/phone/`, en orden |
| Novedades de la versión | `changelogs/<versionCode>.txt` |

Categoría: **Educación**. Correo de contacto: el que hayas elegido. Teléfono y web: se pueden dejar vacíos.

## 4. Contenido de la aplicación

| Formulario | Respuesta |
|---|---|
| Política de privacidad | la dirección de arriba |
| Acceso a la app | Todo está disponible sin restricciones |
| Anuncios | No contiene anuncios |
| Clasificación de contenido | Categoría «todas las demás apps». Todo **No**: ni violencia, ni sexo, ni lenguaje malsonante, ni drogas, ni apuestas; los usuarios no hablan entre sí, no se comparte la ubicación y no hay compras |
| Público objetivo | 13-15, 16-17 y 18 o más. Sin marcar edades de menos de 13: eso obliga a cumplir las normas de apps para niños |
| ¿Puede atraer a niños sin querer? | Es un curso para jóvenes y adultos; los dibujos son solo ilustraciones del vocabulario |
| Seguridad de los datos | ¿Recoge o comparte datos? **No** |
| Identificador de publicidad | **No** lo usa |
| Noticias, salud, finanzas, gobierno | **No** a todo |

Lo de «no recoge datos» es verdad porque el progreso se queda en el móvil y la app no llama a ningún servidor. **Si
una versión lleva la API dentro (cuentas, premium), hay que rehacer** la privacidad, la seguridad de los datos, dar una
dirección para borrar la cuenta y cambiar los pagos: Google Play no deja vender contenido digital con Stripe dentro de
la app, salvo en sus programas de pago alternativo.

## 5. Subir el paquete

```bash
bash tools/app/build.sh bundle
```

1. Prueba y publica → **Prueba cerrada** → crear versión.
2. Acepta la firma de apps de Google Play. Google crea la clave de la app y la nuestra queda como clave de subida.
3. Sube `apps/android/dist/free-english-<versión>-release.aab`.
4. Pega las novedades, añade los correos de los 12 probadores y envía a revisión.
5. Los probadores abren el enlace, aceptan e instalan. Quien tuviera el APK instalado a mano debe **desinstalarlo antes**
   (la firma es distinta) y pierde su progreso.
6. A los 14 días, en el Panel: **Solicitar acceso a producción**. Google suele contestar en 7 días o menos.

Cada versión nueva sube `versionCode` en `android/app/build.gradle`.

## Rehacer las imágenes

`uv run python tools/app/store.py` dibuja el icono y el gráfico. Las capturas se hacen en el emulador con
`adb shell wm size 1080x1920` (Google pide 9:16) y `adb exec-out screencap -p`.
