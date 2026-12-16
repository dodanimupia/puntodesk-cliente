# PuntoDesk

PuntoDesk es la versión con marca propia de [RustDesk](https://github.com/rustdesk/rustdesk) que hace Desarrollando. El código sigue bajo la licencia AGPL-3.0 de RustDesk.

## Qué cambia respecto a RustDesk

- Nombre de la app, íconos, logo y colores (`marca.json` y las imágenes de esta carpeta).
- Identificador de paquete `com.desarrollando.puntodesk`.
- Servidor: si `servidor` está vacío en `marca.json`, la app usa los servidores públicos de RustDesk, que son solo para pruebas. Quien controla debe iniciar sesión con Google o GitHub.
- La compilación (`.github/workflows/flutter-build.yml`) aplica la marca antes de compilar y saca solo los instaladores de Windows, Mac y Android.

## Cómo compilar

1. En la pestaña **Actions**, abre **Flutter Nightly Build** y toca **Run workflow**.
2. Al terminar (entre 1 y 2 horas), los instaladores aparecen en **Releases**, en la versión `nightly`.

Si actualizas el fork desde RustDesk, corre otra vez `python3 marca/preparar_fork.py` antes de compilar.
