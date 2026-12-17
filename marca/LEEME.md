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

## Versión para clientes (con clave de soporte)

Hay dos compilaciones:

- **Pública** (Actions → *Flutter Nightly Build*): la que baja cualquiera desde la web. No trae clave de soporte; se entra con la clave de un solo uso o con la clave fija que se ponga en ese equipo.
- **Para clientes** (Actions → *PuntoDesk para clientes*): igual, pero cada equipo acepta además la **clave de soporte**, aunque nadie esté frente a la computadora. Los instaladores quedan en el borrador privado **clientes** de Releases, que solo ve quien administra el repositorio. No lo publiques: se mandan a cada cliente por un canal privado.

La clave de soporte se guarda solo como secreto de GitHub (**Settings → Secrets and variables → Actions → New repository secret**, nombre `PUNTODESK_CLAVE`, al menos 12 caracteres). El programa lleva su huella con sal, nunca la clave escrita.

- Si en un equipo alguien pone su propia clave fija (**Ajustes → Seguridad → Establecer contraseña permanente**), esa reemplaza a la de soporte en ese equipo.
- La clave de un solo uso sigue funcionando al mismo tiempo.
- Quien tenga el instalador podría, con conocimientos técnicos, sacarle la huella y usarla. Por eso el instalador no va en la web, y a los clientes importantes conviene ponerles su propia clave fija.
- Para cambiar la clave de soporte: cambia el secreto y vuelve a compilar. Los equipos que ya la tienen instalada siguen con la anterior hasta que se actualicen.
