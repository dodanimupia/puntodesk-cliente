#!/usr/bin/env python3
"""
Aplica tu marca al código del cliente (fork de RustDesk).

Se corre desde la RAÍZ del repo del fork, con la carpeta `marca/` dentro:

    python3 marca/aplicar_marca.py            # aplica todo
    python3 marca/aplicar_marca.py --revisar  # solo valida marca.json e íconos

Cambia: nombre de la app, servidor/clave/API fijos (el usuario no puede
cambiarlos), identificadores de paquete de Android/iOS/Mac, colores de la
interfaz, íconos y logo.

Clave de soporte (solo en la versión «para clientes»): si GitHub pasa
PUNTODESK_VARIANTE=clientes y el secreto PUNTODESK_CLAVE, cada equipo con
esa versión acepta esa clave aunque nadie esté frente a la computadora.
La clave nunca se escribe en el código ni en el repositorio: el programa
solo lleva su huella (hash con sal). Si en un equipo alguien pone su propia
clave fija (Ajustes → Seguridad), esa reemplaza a la de soporte.

Si "servidor" está vacío en marca.json, la app usa los servidores públicos
de RustDesk (solo para pruebas: quien controla debe iniciar sesión con
Google o GitHub). Si RustDesk cambia algún archivo y un reemplazo
ya no encuentra lo que busca, el script se detiene y te dice cuál.

Este archivo va en el fork público del cliente (licencia AGPL-3.0).
"""
import base64
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path.cwd()
CARPETA = Path(__file__).resolve().parent


def fallar(msg):
    print(f"\n[marca] ERROR: {msg}\n", file=sys.stderr)
    sys.exit(1)


def leer_config():
    ruta = CARPETA / "marca.json"
    if not ruta.exists():
        fallar(f"No encuentro {ruta}")
    c = json.loads(ruta.read_text(encoding="utf-8"))

    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,29}", c.get("nombre", "")):
        fallar('"nombre" debe tener solo letras, números y guiones, sin espacios (ej. "PuntoDesk" o "PuntoDesk-Pro").')
    if c["nombre"] == "RustDesk":
        fallar('"nombre" no puede ser RustDesk: es una marca registrada de otra empresa.')
    if not re.fullmatch(r"[a-z][a-z0-9]*(\.[a-z][a-z0-9]*){2,}", c.get("id_paquete", "")):
        fallar('"id_paquete" debe ser algo como com.desarrollando.puntodesk (minúsculas, sin guiones).')
    c["publico"] = c.get("servidor", "") == ""
    if not c["publico"]:
        if not re.fullmatch(r"[A-Za-z0-9.-]+", c["servidor"]) or "tuempresa" in c["servidor"]:
            fallar('"servidor" debe ser tu dominio real, ej. puntodesk.miempresa.com (o vacío para probar con los servidores públicos de RustDesk)')
        if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", c.get("clave", "")):
            fallar('"clave" debe ser la clave pública del servidor (44 caracteres, termina en =). '
                   'Está en servidor/datos/hbbs/id_ed25519.pub o en el panel > Instalar.')
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?", c.get("api", "")):
            fallar('"api" debe ser https://tu-dominio')
    c.setdefault("color_acento", c.get("color", ""))
    for k in ("color", "color_acento"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", c.get(k, "")):
            fallar(f'"{k}" debe ser un color hexadecimal, ej. #1A1A2E')
    c.setdefault("descripcion", f"{c['nombre']} escritorio remoto")
    c.setdefault("empresa", c["nombre"])
    for k in ("descripcion", "empresa"):
        if re.search(r'["\\<>&]', c[k]):
            fallar(f'"{k}" no puede tener comillas, barras invertidas ni < > &')
    c["esquema"] = c["nombre"].lower()
    return c


def reemplazar(ruta_rel, patron, nuevo, aplicado=None, veces=None, regex=True):
    """Reemplaza `patron` en un archivo. Si no lo encuentra pero `aplicado`
    sí aparece, asume que ya se había aplicado. Si no, se detiene."""
    ruta = RAIZ / ruta_rel
    if not ruta.exists():
        fallar(f"No existe {ruta_rel}. ¿Estás en la raíz del fork con los submódulos descargados?")
    with ruta.open(encoding="utf-8", newline="") as f:  # respeta los saltos de línea del archivo (Windows usa CRLF)
        texto = f.read()
    if regex:
        nuevo_texto, n = re.subn(patron, lambda _m: nuevo, texto)
    else:
        n = texto.count(patron)
        nuevo_texto = texto.replace(patron, nuevo)
    if n == 0:
        if aplicado and aplicado in texto:
            return
        fallar(f"En {ruta_rel} no encontré: {patron!r}. RustDesk pudo haber cambiado ese archivo; "
               f"ajusta el script en esa línea.")
    if veces is not None and n != veces:
        fallar(f"En {ruta_rel} esperaba {veces} coincidencia(s) de {patron!r} y hubo {n}.")
    with ruta.open("w", encoding="utf-8", newline="") as f:
        f.write(nuevo_texto)
    print(f"  ✓ {ruta_rel} ({n})")


def rust_str(s):
    return json.dumps(s)  # comillas y escapes válidos también en Rust para estos valores


# ---------------------------------------------------------------- textos

def aplicar_servidor(cfg, srv, clave, api):
    reemplazar(cfg, r'pub const RENDEZVOUS_SERVERS: &\[&str\] = &\["[^"]*"\];',
               f'pub const RENDEZVOUS_SERVERS: &[&str] = &[{rust_str(srv)}];')
    reemplazar(cfg, r'pub const RS_PUB_KEY: &str = "[^"]*";',
               f'pub const RS_PUB_KEY: &str = {rust_str(clave)};')
    ajustes = (
        "pub static ref OVERWRITE_SETTINGS: RwLock<HashMap<String, String>> = RwLock::new(HashMap::from([\n"
        f'        ("custom-rendezvous-server".to_owned(), {rust_str(srv)}.to_owned()),\n'
        f'        ("relay-server".to_owned(), {rust_str(srv)}.to_owned()),\n'
        f'        ("api-server".to_owned(), {rust_str(api)}.to_owned()),\n'
        f'        ("key".to_owned(), {rust_str(clave)}.to_owned()),\n'
        "    ]));"
    )
    reemplazar(cfg, r"pub static ref OVERWRITE_SETTINGS: RwLock<HashMap<String, String>> = Default::default\(\);",
               ajustes, aplicado='("api-server".to_owned()', veces=1)


def aplicar_textos(c):
    nombre, srv, clave, api = c["nombre"], c["servidor"], c.get("clave", ""), c.get("api", "")
    anio = date.today().year
    copyright_ = f"© {anio} {c['empresa']}. Basado en RustDesk (AGPL-3.0)."

    print("Servidor y nombre (libs/hbb_common/src/config.rs)")
    cfg = "libs/hbb_common/src/config.rs"
    reemplazar(cfg, r'(pub static ref APP_NAME: RwLock<String> = RwLock::new\()"RustDesk"(\.to_owned\(\)\);)',
               f'pub static ref APP_NAME: RwLock<String> = RwLock::new({rust_str(nombre)}.to_owned());',
               aplicado=f"RwLock::new({rust_str(nombre)}.to_owned())", veces=None)
    if c["publico"]:
        print("  · servidor: los públicos de RustDesk (sin cambios)")
    else:
        aplicar_servidor(cfg, srv, clave, api)

    print("Paquete de escritorio (Cargo.toml)")
    reemplazar("Cargo.toml", r'(\[package\.metadata\.bundle\]\s*\n)name = "RustDesk"',
               f'[package.metadata.bundle]\nname = {rust_str(nombre)}', aplicado=f"name = {rust_str(nombre)}")
    reemplazar("Cargo.toml", r'identifier = "com\.carriez\.rustdesk"', f'identifier = "{c["id_paquete"]}"',
               aplicado=f'identifier = "{c["id_paquete"]}"')
    reemplazar("Cargo.toml", r'description = "RustDesk Remote Desktop"', f'description = {rust_str(c["descripcion"])}',
               aplicado=f'description = {rust_str(c["descripcion"])}')

    print("Windows")
    # Datos del archivo .exe (Propiedades > Detalles y el aviso de Windows): app y empaquetador del instalador
    for toml in ("Cargo.toml", "libs/portable/Cargo.toml"):
        reemplazar(toml, r'(?m)^LegalCopyright = "[^"\r\n]*"', f'LegalCopyright = "{copyright_}"')
        reemplazar(toml, r'(?m)^ProductName = "[^"\r\n]*"', f'ProductName = "{nombre}"')
        reemplazar(toml, r'(?m)^FileDescription = "[^"\r\n]*"', f'FileDescription = "{c["descripcion"]}"')
    reemplazar("libs/portable/Cargo.toml", r'(?m)^description = "[^"\r\n]*"', f'description = "{c["descripcion"]}"')
    rc = "flutter/windows/runner/Runner.rc"
    reemplazar(rc, r'VALUE "CompanyName", "[^"]*"', f'VALUE "CompanyName", "{c["empresa"]}"')
    reemplazar(rc, r'VALUE "FileDescription", "[^"]*"', f'VALUE "FileDescription", "{c["descripcion"]}"')
    reemplazar(rc, r'VALUE "LegalCopyright", "[^"]*"', f'VALUE "LegalCopyright", "{copyright_}"')
    reemplazar(rc, r'VALUE "ProductName", "[^"]*"', f'VALUE "ProductName", "{nombre}"')

    print("Mac")
    xc = "flutter/macos/Runner/Configs/AppInfo.xcconfig"
    reemplazar(xc, r"PRODUCT_NAME = [^\r\n]*", f"PRODUCT_NAME = {nombre}")
    reemplazar(xc, r"PRODUCT_BUNDLE_IDENTIFIER = [^\r\n]*", f"PRODUCT_BUNDLE_IDENTIFIER = {c['id_paquete']}")
    reemplazar(xc, r"PRODUCT_COPYRIGHT = [^\r\n]*", f"PRODUCT_COPYRIGHT = {copyright_}")
    reemplazar("flutter/macos/Runner/Info.plist", r"<string>rustdesk</string>", f"<string>{c['esquema']}</string>",
               aplicado=f"<string>{c['esquema']}</string>")
    # build.py busca la app como RustDesk.app; ahora se llama como tu marca
    reemplazar("build.py", "RustDesk.app", f"{nombre}.app", aplicado=f"{nombre}.app", regex=False)
    reemplazar("build.py", "RustDesk Installer", f"{nombre} Installer", aplicado=f"{nombre} Installer", regex=False)

    print("Android")
    reemplazar("flutter/android/app/build.gradle", r'applicationId "com\.carriez\.flutter_hbb"',
               f'applicationId "{c["id_paquete"]}"', aplicado=f'applicationId "{c["id_paquete"]}"')
    man = "flutter/android/app/src/main/AndroidManifest.xml"
    reemplazar(man, r'android:label="RustDesk"', f'android:label="{nombre}"', aplicado=f'android:label="{nombre}"')
    reemplazar(man, r'android:label="RustDesk Input"', f'android:label="{nombre} Input"',
               aplicado=f'android:label="{nombre} Input"')
    reemplazar(man, r'android:scheme="rustdesk"', f'android:scheme="{c["esquema"]}"',
               aplicado=f'android:scheme="{c["esquema"]}"')
    reemplazar("flutter/android/app/src/main/res/values/strings.xml", "RustDesk", nombre,
               aplicado=f">{nombre}<", regex=False)

    print("iPhone y iPad")
    ios = "flutter/ios/Runner/Info.plist"
    reemplazar(ios, r"<string>RustDesk</string>", f"<string>{nombre}</string>", aplicado=f"<string>{nombre}</string>")
    reemplazar(ios, r"<string>rustdesk</string>", f"<string>{c['esquema']}</string>",
               aplicado=f"<string>{c['esquema']}</string>")
    reemplazar("flutter/ios/Runner.xcodeproj/project.pbxproj", r"PRODUCT_BUNDLE_IDENTIFIER = com\.carriez\.flutterHbb;",
               f"PRODUCT_BUNDLE_IDENTIFIER = {c['id_paquete']};", aplicado=f"PRODUCT_BUNDLE_IDENTIFIER = {c['id_paquete']};")

    print("Colores de la interfaz")
    hexa = c["color"][1:].upper()
    acento = c["color_acento"][1:].upper()
    comun = "flutter/lib/common.dart"
    reemplazar(comun, r"static const Color accent = Color\(0xFF[0-9A-Fa-f]{6}\);", f"static const Color accent = Color(0xFF{acento});")
    reemplazar(comun, r"static const Color accent50 = Color\(0x77[0-9A-Fa-f]{6}\);", f"static const Color accent50 = Color(0x77{acento});")
    reemplazar(comun, r"static const Color accent80 = Color\(0xAA[0-9A-Fa-f]{6}\);", f"static const Color accent80 = Color(0xAA{acento});")
    reemplazar(comun, r"static const Color button = Color\(0xFF[0-9A-Fa-f]{6}\);", f"static const Color button = Color(0xFF{hexa});")
    reemplazar(comun, r"static const Color idColor = Color\(0xFF[0-9A-Fa-f]{6}\);", f"static const Color idColor = Color(0xFF{hexa});")


# ---------------------------------------------------------------- íconos

def cargar_imagen(nombre_archivo, minimo):
    try:
        from PIL import Image
    except ImportError:
        fallar("Falta Pillow para generar los íconos: pip install pillow")
    ruta = CARPETA / nombre_archivo
    if not ruta.exists():
        return None
    im = Image.open(ruta).convert("RGBA")
    if min(im.size) < minimo:
        fallar(f"{nombre_archivo} mide {im.size[0]}x{im.size[1]}; necesito al menos {minimo}x{minimo}.")
    return im


def cuadrar(im):
    """Centra la imagen en un lienzo cuadrado transparente."""
    from PIL import Image
    lado = max(im.size)
    lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    lienzo.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2))
    return lienzo


def silueta(im, color):
    """Ícono de un solo color a partir de la transparencia (para notificaciones y barra de menú)."""
    from PIL import Image
    alfa = im.getchannel("A")
    plano = Image.new("RGBA", im.size, color + (0,))
    plano.putalpha(alfa)
    return plano


def con_margen(im, proporcion):
    from PIL import Image
    lado = im.width
    interior = round(lado * proporcion)
    lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    lienzo.paste(im.resize((interior, interior), Image.LANCZOS), ((lado - interior) // 2,) * 2)
    return lienzo


def aplicar_iconos(c):
    from PIL import Image
    icono = cargar_imagen(c.get("icono", "icono.png"), 512)
    if icono is None:
        if os.environ.get("GITHUB_ACTIONS"):
            fallar("No está marca/icono.png en el repositorio. RustDesk ignora los .png en .gitignore: "
                   "corre preparar_fork.py (agrega la excepción) y vuelve a subir los íconos.")
        print("Íconos: no hay marca/icono.png; se quedan los de RustDesk (debes cambiarlos antes de vender).")
        return
    icono = cuadrar(icono)
    # Versión de un solo color (bandeja del sistema, notificaciones). Si no hay, se usa el ícono completo.
    mono = cargar_imagen(c.get("icono_monocromo", "icono-mono.png"), 256)
    mono = cuadrar(mono) if mono is not None else icono
    print("Íconos")

    def guardar_png(ruta_rel, imagen=None, transform=None):
        ruta = RAIZ / ruta_rel
        if not ruta.exists():
            fallar(f"No existe {ruta_rel}")
        tam = Image.open(ruta).size
        base = imagen or icono
        if transform:
            base = transform(base)
        base.resize(tam, Image.LANCZOS).save(ruta, "PNG")

    def guardar_ico(ruta_rel, tamanos):
        im = icono.resize((256, 256), Image.LANCZOS)
        im.save(RAIZ / ruta_rel, format="ICO", sizes=[(s, s) for s in tamanos])

    # Escritorio
    for p in ["res/icon.png", "res/mac-icon.png", "res/32x32.png", "res/64x64.png", "res/128x128.png", "res/128x128@2x.png"]:
        guardar_png(p)
    guardar_png("res/mac-tray-light-x2.png", imagen=mono, transform=lambda i: silueta(i, (0, 0, 0)))
    guardar_png("res/mac-tray-dark-x2.png", imagen=mono, transform=lambda i: silueta(i, (255, 255, 255)))
    guardar_ico("res/icon.ico", [16, 24, 32, 48, 64, 128, 256])
    guardar_ico("res/tray-icon.ico", [16, 24, 32])
    guardar_ico("flutter/windows/runner/resources/app_icon.ico", [16, 24, 32, 48, 64, 128, 256])
    icono.resize((1024, 1024), Image.LANCZOS).save(RAIZ / "flutter/macos/Runner/AppIcon.icns", format="ICNS")

    # Android
    for carpeta in sorted((RAIZ / "flutter/android/app/src/main/res").glob("mipmap-*")):
        rel = carpeta.relative_to(RAIZ)
        for nombre in ("ic_launcher.png", "ic_launcher_round.png"):
            if (carpeta / nombre).exists():
                guardar_png(f"{rel}/{nombre}")
        if (carpeta / "ic_launcher_foreground.png").exists():
            guardar_png(f"{rel}/ic_launcher_foreground.png", transform=lambda i: con_margen(i, 0.62))
        if (carpeta / "ic_stat_logo.png").exists():
            guardar_png(f"{rel}/ic_stat_logo.png", imagen=mono, transform=lambda i: silueta(i, (255, 255, 255)))

    # iPhone y iPad (sin transparencia: Apple la rechaza en el ícono de la tienda)
    def sin_transparencia(i):
        fondo = Image.new("RGBA", i.size, (255, 255, 255, 255))
        fondo.alpha_composite(i)
        return fondo.convert("RGB").convert("RGBA")

    for p in sorted((RAIZ / "flutter/ios/Runner/Assets.xcassets/AppIcon.appiconset").glob("*.png")):
        ruta = p.relative_to(RAIZ)
        tam = Image.open(p).size
        sin_transparencia(icono).convert("RGB").resize(tam, Image.LANCZOS).save(p, "PNG")
        print(f"  ✓ {ruta}")

    # Ícono dentro de la interfaz
    icono.resize((256, 256), Image.LANCZOS).save(RAIZ / "flutter/assets/icon.png", "PNG")
    print("  ✓ escritorio, Android, iOS e ícono de la interfaz")

    logo = cargar_imagen(c.get("logo", "logo.png"), 60)
    if logo is not None:
        logo.thumbnail((600, 120), Image.LANCZOS)  # se muestra a máx. 300x60 (doble para pantallas retina)
        logo.save(RAIZ / "flutter/assets/logo.png", "PNG")
        print("  ✓ flutter/assets/logo.png (logo en la ventana principal)")
    # La app usa logo_light.png con tema claro y logo_dark.png con tema oscuro, si existen.
    for clave, destino in (("logo_claro", "logo_light.png"), ("logo_oscuro", "logo_dark.png")):
        variante = cargar_imagen(c.get(clave, ""), 60) if c.get(clave) else None
        if variante is not None:
            variante.thumbnail((600, 120), Image.LANCZOS)
            variante.save(RAIZ / "flutter/assets" / destino, "PNG")
            print(f"  ✓ flutter/assets/{destino}")


def ajustar(ruta_rel, viejo, nuevo, minimo=1):
    """Cambio de diseño. Si RustDesk cambió ese código, avisa y sigue: el diseño no debe frenar la compilación."""
    ruta = RAIZ / ruta_rel
    with ruta.open(encoding="utf-8", newline="") as f:
        texto = f.read()
    if "\r\n" in texto:  # copia de Windows
        viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
    n = texto.count(nuevo) if viejo not in texto else texto.count(viejo)
    if viejo not in texto:
        estado = "ya estaba" if nuevo in texto else "AVISO: no lo encontré"
        print(f"  · {ruta_rel}: {estado} ({viejo.strip()[:50]})")
        return
    if n < minimo:
        print(f"  · AVISO {ruta_rel}: esperaba {minimo} y hay {n} ({viejo.strip()[:50]})")
    with ruta.open("w", encoding="utf-8", newline="") as f:
        f.write(texto.replace(viejo, nuevo))
    print(f"  ✓ {ruta_rel} ({n}) {viejo.strip()[:40]} → {nuevo.strip()[:40]}")


def aplicar_diseno(c):
    print("Diseño de la app")
    tema = "flutter/lib/common.dart"
    # Esquinas casi rectas en diálogos, botones, campos y menús
    ajustar(tema, "borderRadius: BorderRadius.circular(18.0),", "borderRadius: BorderRadius.circular(6.0),", 4)
    ajustar(tema, "borderRadius: BorderRadius.circular(8.0),", "borderRadius: BorderRadius.circular(4.0),", 4)
    ajustar(tema, "BorderRadius.all(Radius.circular(8.0))", "BorderRadius.all(Radius.circular(4.0))", 2)
    ajustar(tema, "BorderRadius.circular(8),", "BorderRadius.circular(4),", 2)
    ajustar("flutter/lib/common/widgets/peer_card.dart", "final double _cardRadius = 16;", "final double _cardRadius = 6;")
    ajustar("flutter/lib/common/widgets/peer_card.dart", "final double _tileRadius = 5;", "final double _tileRadius = 3;")
    con = "flutter/lib/desktop/pages/connection_page.dart"
    ajustar(con, "borderRadius: const BorderRadius.all(Radius.circular(13)),", "borderRadius: const BorderRadius.all(Radius.circular(6)),")
    ajustar(con, "borderRadius: BorderRadius.circular(8),", "borderRadius: BorderRadius.circular(4),")
    # El ID que vas a marcar, más grande
    ajustar(con, "fontFamily: 'WorkSans',\n                            fontSize: 22,",
            "fontFamily: 'WorkSans',\n                            fontSize: 30,")
    inicio = "flutter/lib/desktop/pages/desktop_home_page.dart"
    # Tu propio ID, un poco más discreto
    ajustar(inicio, "style: TextStyle(\n                          fontSize: 22,\n                        ),",
            "style: TextStyle(\n                          fontSize: 18,\n                        ),")
    # Tarjeta de permisos: azul marino de la marca en vez del degradado rosado
    ajustar(inicio, "Color.fromARGB(255, 226, 66, 188),", f"Color(0xFF{c['color'][1:].upper()}),")
    ajustar(inicio, "Color.fromARGB(255, 244, 114, 124),", "Color(0xFF2B2B45),")
    ajustar(inicio, "borderColor: Colors.white,\n                                      textSize: 20,\n                                      radius: 10,",
            f"borderColor: Color(0xFF{c['color_acento'][1:].upper()}),\n                                      textSize: 20,\n                                      radius: 4,")
    # Sin «Powered by RustDesk» en la pantalla de inicio (el crédito y la licencia siguen en Ajustes > Acerca de)
    reemplazar("libs/hbb_common/src/config.rs",
               r"pub static ref BUILTIN_SETTINGS: RwLock<HashMap<String, String>> = Default::default\(\);",
               "pub static ref BUILTIN_SETTINGS: RwLock<HashMap<String, String>> = RwLock::new(HashMap::from([(\"hide-powered-by-me\".to_owned(), \"Y\".to_owned())]));",
               aplicado='("hide-powered-by-me".to_owned(), "Y".to_owned())')


def aplicar_clave_soporte():
    """Clave de soporte de la versión para clientes (ver la explicación arriba)."""
    variante = os.environ.get("PUNTODESK_VARIANTE", "").strip()
    clave = os.environ.get("PUNTODESK_CLAVE", "")
    if variante != "clientes":
        print("[marca] Versión pública: sin clave de soporte.")
        return
    if not clave:
        fallar("La versión para clientes necesita el secreto PUNTODESK_CLAVE en GitHub "
               "(repositorio → Settings → Secrets and variables → Actions).")
    if len(clave) < 12:
        fallar("La clave de soporte (secreto PUNTODESK_CLAVE) debe tener al menos 12 caracteres.")
    # Mismo formato que la «contraseña preestablecida» de RustDesk (HARD_SETTINGS):
    # "00" + base64(sha256(clave + sal)), con la sal aparte. La sal sale de la misma
    # clave para que todas las compilaciones tengan la misma huella (así «Recordar
    # contraseña» sigue sirviendo cuando un cliente se actualiza).
    sal = hashlib.sha256(("puntodesk-sal:" + clave).encode("utf-8")).hexdigest()[:32]
    huella = "00" + base64.b64encode(hashlib.sha256(clave.encode("utf-8") + sal.encode("utf-8")).digest()).decode("ascii")
    reemplazar("libs/hbb_common/src/config.rs",
               r"pub static ref HARD_SETTINGS: RwLock<HashMap<String, String>> = Default::default\(\);",
               "pub static ref HARD_SETTINGS: RwLock<HashMap<String, String>> = RwLock::new(HashMap::from(["
               f"(\"password\".to_owned(), {rust_str(huella)}.to_owned()), "
               f"(\"salt\".to_owned(), {rust_str(sal)}.to_owned())]));",
               aplicado='("salt".to_owned(), ')
    print("[marca] Versión para clientes: clave de soporte puesta (solo su huella).")


def main():
    # La consola de Windows en GitHub usa cp1252 y no puede imprimir ✓; se fuerza UTF-8.
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    c = leer_config()
    if "--revisar" in sys.argv:
        cargar_imagen(c.get("icono", "icono.png"), 512)
        print(f"[marca] marca.json está bien: {c['nombre']} → {c['servidor'] or 'servidores públicos de RustDesk'}")
        return
    print(f"[marca] Aplicando {c['nombre']} ({c['id_paquete']}) con servidor {c['servidor'] or 'público de RustDesk'}\n")
    aplicar_textos(c)
    aplicar_iconos(c)
    aplicar_diseno(c)
    aplicar_clave_soporte()
    print("\n[marca] Listo.")


if __name__ == "__main__":
    main()
