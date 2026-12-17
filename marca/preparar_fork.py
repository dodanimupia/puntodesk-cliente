#!/usr/bin/env python3
"""
Prepara los flujos de GitHub Actions del fork. Se corre UNA vez (y otra vez
si cambias el nombre de la app o actualizas el fork desde RustDesk), desde la
raíz del fork:

    python3 marca/preparar_fork.py
    git add -A && git commit -m "Marca propia" && git push

Hace esto:
  1. Agrega el paso "Aplicar marca propia" justo después de descargar el
     código en cada compilación (así la marca se aplica en los servidores
     de GitHub, incluido el submódulo hbb_common).
  2. Cambia las rutas RustDesk.app por TuMarca.app en la compilación de Mac.
  3. Nombra los instaladores con tu marca (puntodesk-1.5.5-x86_64.exe, etc.).
  4. Compila solo Windows, Mac y Android. Apaga Linux, iPhone (necesita
     cuenta de Apple), la versión vieja de 32 bits y las pruebas internas de
     RustDesk, que no hacen falta para sacar instaladores.
  5. Salta la firma con el servicio privado de RustDesk (que tu fork no
     tiene). Si algún día pones tu propio servicio, crea el secreto
     SIGN_BASE_URL en GitHub y se usará ese.
  6. Quita la compilación automática de cada noche (solo correrá cuando tú
     la lances), da permiso para publicar los instaladores en Releases y
     agrega la opción «plataformas» al botón Run workflow para compilar
     todas o solo Windows, Mac o Android.
  7. Borra los flujos de pruebas de RustDesk que se disparan con cada cambio.
  8. Hace que git suba los íconos de marca/ (RustDesk ignora todos los .png).
  9. Firma la app de Mac de forma básica (ad-hoc) antes de armar el .dmg. Sin
     eso, macOS dice que la app «está dañada»; con eso solo pide «Abrir igualmente».
 10. Windows: el programa dentro del instalador se llama como la marca
     (PuntoDesk.exe y no rustdesk.exe). El instalador de RustDesk copia la
     carpeta tal cual y después busca «<Marca>.exe»; con otro nombre sale
     «Windows no puede encontrar el archivo …\\PuntoDesk.exe».
 11. Versión para clientes: agrega el flujo «PuntoDesk para clientes», que
     compila con la clave de soporte (secreto PUNTODESK_CLAVE) y deja los
     instaladores en el borrador privado «clientes» de Releases. En esa
     versión no se suben «Artifacts» de Actions (en un repositorio público
     cualquiera con cuenta de GitHub puede bajarlos).
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path.cwd()
FLUJOS = RAIZ / ".github/workflows"
FLUJO = FLUJOS / "flutter-build.yml"
NOCTURNO = FLUJOS / "flutter-nightly.yml"
CLIENTES_FLUJO = FLUJOS / "puntodesk-clientes.yml"
TITULO = "Aplicar marca propia"
NO_CLIENTES = "inputs.upload-tag != 'clientes'"
# Pasos que suben a «Artifacts» de Actions lo ya compilado: en la versión para
# clientes no se suben, porque el programa lleva la huella de la clave de soporte.
PASOS_SIN_ARTEFACTO_CLIENTES = [
    "Upload unsigned",
    "Upload unsigned macOS app",
    "Upload Rustdesk library to Artifacts",
    "Upload Artifacts",
]
# El APK universal necesita esos Artifacts; la versión para clientes no lo arma.
TRABAJOS_SIN_CLIENTES = ["build-rustdesk-android-universal"]

TRABAJOS_APAGADOS = [
    "generate-sbom",
    "build-for-windows-sciter",
    "build-rustdesk-ios",
    "publish-signed-update-metadata",
    "publish_unsigned",
    "build-rustdesk-linux",
    "build-rustdesk-linux-riscv64",
    "build-rustdesk-linux-sciter",
    "build-appimage",
    "build-flatpak",
]
PASOS_APAGADOS = [
    "Run the Rust tests",
    "Run the Dart tests",
    "Test verified updates",
    "Build msi",
    "Build pre-built MSI template",
    "Upload unsigned msi template",
]
# Trabajos que se compilan según la opción «plataformas» del botón Run workflow
POR_PLATAFORMA = {
    "build-RustDeskTempTopMostWindow": "windows",
    "build-for-windows-flutter": "windows",
    "build-for-macOS": "mac",
    "build-rustdesk-android": "android",
    "build-rustdesk-android-universal": "android",
}
FLUJOS_QUITAR = [
    "ci.yml",
    "flutter-ci.yml",
    "flutter-tag.yml",
    "fdroid.yml",
    "clear-cache.yml",
    "pr-evidence-check.yml",
    "update-webpki-roots.yml",
]


def fallar(msg):
    print(f"[preparar] ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def paso(indent):
    i = " " * indent
    return (
        f"{i}- name: {TITULO}\n"
        f"{i}  shell: bash\n"
        + env_marca(i) +
        f"{i}  run: |\n"
        f'{i}    PY="$(command -v python3 || command -v python)"\n'
        f'{i}    "$PY" -m pip install --quiet pillow || "$PY" -m pip install --quiet --break-system-packages pillow\n'
        f'{i}    "$PY" marca/aplicar_marca.py\n'
        "\n"
    )


def env_marca(i):
    return (
        f"{i}  env:\n"
        f"{i}    PUNTODESK_VARIANTE: ${{{{ inputs.upload-tag }}}}\n"
        f"{i}    PUNTODESK_CLAVE: ${{{{ inputs.upload-tag == 'clientes' && secrets.PUNTODESK_CLAVE || '' }}}}\n"
    )


def env_pasos_marca(texto):
    """A los pasos de marca que ya existían, les pasa la variante y la clave de soporte."""
    patron = re.compile(r"^( *)- name: " + re.escape(TITULO) + r"\n\1  shell: bash\n(?!\1  env:)", re.M)
    return patron.subn(lambda m: f"{m.group(1)}- name: {TITULO}\n{m.group(1)}  shell: bash\n" + env_marca(m.group(1)), texto)


def borrador_para_clientes(texto):
    """En la versión para clientes, cada «Publish …» sube al borrador privado, no a una versión pública."""
    lineas = texto.splitlines(keepends=True)
    salida = []
    n = 0
    for k, l in enumerate(lineas):
        salida.append(l)
        m = re.match(r"^( +)prerelease: true$", l.rstrip("\n"))
        if not m:
            continue
        siguiente = lineas[k + 1] if k + 1 < len(lineas) else ""
        if siguiente.startswith(f"{m.group(1)}draft:"):
            continue
        salida.append(f"{m.group(1)}draft: ${{{{ inputs.upload-tag == 'clientes' }}}}\n")
        n += 1
    return "".join(salida), n


def _con_condicion(actual, extra):
    interior = actual[3:-2].strip() if actual.startswith("${{") else actual
    return f"${{{{ ({interior}) && {extra} }}}}"


def paso_sin_clientes(texto, nombre):
    """Agrega «y no es la versión para clientes» a la condición de cada paso con ese nombre."""
    lineas = texto.splitlines(keepends=True)
    k = 0
    encontrados = 0
    while k < len(lineas):
        m = re.match(r"^( +)- name: (.*)$", lineas[k].rstrip("\n"))
        if not m or m.group(2).strip() != nombre:
            k += 1
            continue
        encontrados += 1
        ind = m.group(1) + "  "
        j = k + 1
        hecho = False
        while j < len(lineas) and (lineas[j].strip() == "" or lineas[j].startswith(ind)):
            c = re.match(rf"^{ind}if: (.*)$", lineas[j].rstrip("\n"))
            if c:
                if NO_CLIENTES not in c.group(1):
                    lineas[j] = f"{ind}if: {_con_condicion(c.group(1).strip(), NO_CLIENTES)}\n"
                hecho = True
                break
            j += 1
        if not hecho:
            lineas.insert(k + 1, f"{ind}if: ${{{{ {NO_CLIENTES} }}}}\n")
        k += 1
    if encontrados == 0:
        print(f"[preparar] aviso: no encontré el paso «{nombre}»; sigo.")
    return "".join(lineas)


def trabajo_sin_clientes(texto, trabajo):
    lineas = texto.splitlines(keepends=True)
    try:
        i = next(k for k, l in enumerate(lineas) if l.rstrip("\n") == f"  {trabajo}:")
    except StopIteration:
        print(f"[preparar] aviso: no existe el trabajo {trabajo}; sigo.")
        return texto
    k = i + 1
    while k < len(lineas) and not re.match(r"^    steps:|^    uses:|^  \S", lineas[k]):
        m = re.match(r"^    if: (.*)$", lineas[k].rstrip("\n"))
        if m:
            if NO_CLIENTES not in m.group(1):
                lineas[k] = f"    if: {_con_condicion(m.group(1).strip(), NO_CLIENTES)}\n"
            return "".join(lineas)
        k += 1
    lineas.insert(i + 1, f"    if: ${{{{ {NO_CLIENTES} }}}}\n")
    return "".join(lineas)


FLUJO_CLIENTES = """name: PuntoDesk para clientes (con clave de soporte)

# Compila PuntoDesk con la clave de soporte (secreto PUNTODESK_CLAVE).
# Los instaladores quedan en el borrador privado «clientes» de Releases:
# solo lo ve quien administra este repositorio. No lo publiques.

on:
  workflow_dispatch:
    inputs:
      plataformas:
        description: Qué compilar
        type: choice
        default: todas
        options: [todas, windows, mac, android]

jobs:
  preparar-borrador:
    name: Preparar el borrador privado
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - name: Revisar el secreto y crear el borrador «clientes»
        env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
          TIENE_CLAVE: ${{ secrets.PUNTODESK_CLAVE != '' }}
        run: |
          if [ "$TIENE_CLAVE" != "true" ]; then
            echo "::error::Falta el secreto PUNTODESK_CLAVE (Settings → Secrets and variables → Actions)."
            exit 1
          fi
          estado=$(gh api "repos/$GH_REPO/releases?per_page=100" --jq '[.[] | select(.tag_name == "clientes") | .draft | tostring][0] // "no"')
          if [ "$estado" = "true" ]; then
            echo "El borrador «clientes» ya existe."
          elif [ "$estado" = "false" ]; then
            echo "::error::La versión «clientes» está publicada y cualquiera puede bajarla. Vuélvela borrador o bórrala antes de compilar."
            exit 1
          else
            gh api -X POST "repos/$GH_REPO/releases" -f tag_name=clientes -f target_commitish="$GITHUB_SHA" \\
              -f name="PuntoDesk para clientes (privado)" -F draft=true -F prerelease=true \\
              -f body="Instaladores con la clave de soporte. Es un borrador: solo lo ve quien administra el repositorio. No lo publiques." > /dev/null
            echo "Borrador «clientes» creado."
          fi

  compilar:
    needs: [preparar-borrador]
    permissions:
      contents: write
    uses: ./.github/workflows/flutter-build.yml
    secrets: inherit
    with:
      upload-artifact: true
      upload-tag: "clientes"
      plataformas: ${{ inputs.plataformas || 'todas' }}
"""


def insertar_pasos(texto):
    """Inserta el paso después de cada checkout del repo principal (con submodules: recursive)."""
    lineas = texto.splitlines(keepends=True)
    salida = []
    i = 0
    insertados = 0
    while i < len(lineas):
        linea = lineas[i]
        m = re.match(r"^(\s*)- (?:name: .*|uses: actions/checkout@.*)$", linea.rstrip("\n"))
        if not m:
            salida.append(linea)
            i += 1
            continue
        indent = len(m.group(1))
        fin = i + 1
        while fin < len(lineas):
            l = lineas[fin]
            if l.strip() == "":
                fin += 1
                continue
            sangria = len(l) - len(l.lstrip(" "))
            if sangria <= indent:
                break
            fin += 1
        bloque = "".join(lineas[i:fin])
        salida.append(bloque)
        es_checkout_principal = "actions/checkout@" in bloque and "submodules: recursive" in bloque and "repository:" not in bloque
        siguiente = lineas[fin] if fin < len(lineas) else ""
        if es_checkout_principal and TITULO not in siguiente:
            if not bloque.endswith("\n\n"):
                salida.append("\n")
            salida.append(paso(indent))
            insertados += 1
        i = fin
    return "".join(salida), insertados


def apagar_trabajo(texto, trabajo):
    """Pone `if: false` a un trabajo (job) completo."""
    lineas = texto.splitlines(keepends=True)
    try:
        i = next(k for k, l in enumerate(lineas) if l.rstrip("\n") == f"  {trabajo}:")
    except StopIteration:
        print(f"[preparar] aviso: no existe el trabajo {trabajo} (RustDesk lo quitó); sigo.")
        return texto
    k = i + 1
    while k < len(lineas) and not re.match(r"^    steps:|^    uses:|^  \S", lineas[k]):
        if re.match(r"^    if: ", lineas[k]):
            lineas[k] = "    if: false\n"
            return "".join(lineas)
        k += 1
    lineas.insert(i + 1, "    if: false\n")
    return "".join(lineas)


def condicionar_trabajo(texto, trabajo, plataforma):
    """Hace que el trabajo corra solo si se pidió «todas» o esa plataforma."""
    cond = f"(inputs.plataformas == 'todas' || inputs.plataformas == '{plataforma}')"
    lineas = texto.splitlines(keepends=True)
    try:
        i = next(k for k, l in enumerate(lineas) if l.rstrip("\n") == f"  {trabajo}:")
    except StopIteration:
        fallar(f"No existe el trabajo {trabajo}; RustDesk cambió el flujo.")
    k = i + 1
    while k < len(lineas) and not re.match(r"^    steps:|^    uses:|^  \S", lineas[k]):
        m = re.match(r"^    if: (.*)$", lineas[k].rstrip("\n"))
        if m:
            actual = m.group(1).strip()
            if "inputs.plataformas" in actual:
                return texto
            interior = actual[3:-2].strip() if actual.startswith("${{") else actual
            lineas[k] = f"    if: ${{{{ ({interior}) && {cond} }}}}\n"
            return "".join(lineas)
        k += 1
    lineas.insert(i + 1, f"    if: ${{{{ {cond} }}}}\n")
    return "".join(lineas)


def exe_windows_con_marca(texto, nombre):
    """En «Build self-extracted executable», renombra rustdesk.exe a <Marca>.exe antes de empaquetar."""
    aviso = "# PuntoDesk: el programa se llama como la marca"
    patron = re.compile(
        r"^( +)(?:" + re.escape(aviso) + r"[^\n]*\n\1mv \.\./\.\./rustdesk/[A-Za-z0-9-]+\.exe \.\./\.\./rustdesk/[A-Za-z0-9-]+\.exe\n\1)?"
        r"python3 \./generate\.py -f \.\./\.\./rustdesk/ -o \. -e \.\./\.\./rustdesk/[A-Za-z0-9-]+\.exe$",
        re.M,
    )
    def rep(m):
        i = m.group(1)
        return (f"{i}{aviso} (el instalador busca {nombre}.exe)\n"
                f"{i}mv ../../rustdesk/rustdesk.exe ../../rustdesk/{nombre}.exe\n"
                f"{i}python3 ./generate.py -f ../../rustdesk/ -o . -e ../../rustdesk/{nombre}.exe")
    texto, n = patron.subn(rep, texto)
    if n != 1:
        fallar(f"Esperaba 1 paso que empaqueta el .exe de Windows y encontré {n}; RustDesk cambió el flujo.")
    return texto


def firmar_mac_adhoc(texto, nombre):
    """En el paso «create unsigned dmg», firma la app (ad-hoc) justo antes de crear el .dmg."""
    marca_linea = "# PuntoDesk: firma ad-hoc"
    if marca_linea in texto:
        return texto
    lineas = texto.splitlines(keepends=True)
    try:
        i = next(k for k, l in enumerate(lineas) if l.rstrip("\n") == "      - name: create unsigned dmg")
    except StopIteration:
        fallar("No encontré el paso «create unsigned dmg» de Mac; RustDesk cambió el flujo.")
    j = i + 1
    while j < len(lineas) and not lineas[j].lstrip().startswith("create-dmg "):
        if re.match(r"^      - ", lineas[j]):
            fallar("El paso «create unsigned dmg» ya no llama a create-dmg; revisa el script.")
        j += 1
    sangria = lineas[j][: len(lineas[j]) - len(lineas[j].lstrip())]
    app = f"./flutter/build/macos/Build/Products/Release/{nombre}.app"
    lineas[j:j] = [
        f"{sangria}{marca_linea} (sin certificado de Apple; evita el aviso «está dañada»)\n",
        f'{sangria}xattr -cr "{app}"\n',
        f'{sangria}codesign --force --deep --sign - "{app}"\n',
        f'{sangria}codesign --verify --deep --verbose=2 "{app}"\n',
    ]
    return "".join(lineas)


def apagar_paso(texto, nombre):
    """Pone `if: false` a cada paso con ese nombre."""
    lineas = texto.splitlines(keepends=True)
    encontrados = 0
    k = 0
    while k < len(lineas):
        if lineas[k].rstrip("\n") != f"      - name: {nombre}":
            k += 1
            continue
        encontrados += 1
        j = k + 1
        hecho = False
        while j < len(lineas) and not re.match(r"^      - |^    \S|^  \S", lineas[j]):
            if re.match(r"^        if: ", lineas[j]):
                lineas[j] = "        if: false\n"
                hecho = True
                break
            j += 1
        if not hecho:
            lineas.insert(k + 1, "        if: false\n")
        k += 1
    if encontrados == 0:
        print(f"[preparar] aviso: no encontré el paso «{nombre}»; sigo.")
    return "".join(lineas)


def main():
    marca = json.loads((RAIZ / "marca/marca.json").read_text(encoding="utf-8"))
    nombre = marca["nombre"]
    archivo = nombre.lower()
    if not FLUJO.exists():
        fallar("Corre esto desde la raíz del fork (no encuentro .github/workflows/flutter-build.yml).")

    texto = FLUJO.read_text(encoding="utf-8")
    if TITULO in texto:
        print("[preparar] Los pasos de marca ya estaban; solo actualizo lo demás.")
        insertados = 0
    else:
        texto, insertados = insertar_pasos(texto)
        if insertados == 0:
            fallar("No encontré los pasos de checkout. RustDesk cambió el flujo; revisa el script.")

    # Rutas de la app de Mac (el .app se llama como tu marca). Funciona también si cambias de nombre.
    texto = re.sub(r'(Products/Release/|--icon "|--hide-extension ")[A-Za-z0-9-]+\.app', lambda m: f"{m.group(1)}{nombre}.app", texto)
    texto = re.sub(r"(\.app/Contents/MacOS/)[A-Za-z0-9-]+ ", lambda m: f"{m.group(1)}{nombre} ", texto)
    # Nombres de los instaladores
    texto = re.sub(r"\b[a-z0-9]+-\$\{\{ env\.VERSION \}\}", f"{archivo}-${{{{ env.VERSION }}}}", texto)
    texto = re.sub(r"\b[a-z0-9]+-\$\{VERSION\}", f"{archivo}-${{VERSION}}", texto)
    texto = re.sub(r"\./SignOutput/[a-z0-9]+-\*", f"./SignOutput/{archivo}-*", texto)
    texto = re.sub(r"\b[a-z0-9]+\*-\$\{\{ matrix\.job\.arch \}\}\.dmg", f"{archivo}*-${{{{ matrix.job.arch }}}}.dmg", texto)
    # Sin el secreto SIGN_BASE_URL, la firma de RustDesk falla; '-2' la salta.
    texto = texto.replace('SIGN_BASE_URL: "${{ secrets.SIGN_BASE_URL }}"', "SIGN_BASE_URL: \"${{ secrets.SIGN_BASE_URL || '-2' }}\"")
    texto = firmar_mac_adhoc(texto, nombre)
    texto = exe_windows_con_marca(texto, nombre)
    for t in TRABAJOS_APAGADOS:
        texto = apagar_trabajo(texto, t)
    for p in PASOS_APAGADOS:
        texto = apagar_paso(texto, p)
    if "      plataformas:" not in texto:
        texto = texto.replace(
            "      publish-update-metadata:\n        type: boolean\n        default: false\n",
            "      publish-update-metadata:\n        type: boolean\n        default: false\n"
            "      plataformas:\n        type: string\n        default: \"todas\"\n", 1)
        if "      plataformas:" not in texto:
            fallar("No pude agregar la entrada «plataformas» al flujo.")
    for t, plat in POR_PLATAFORMA.items():
        texto = condicionar_trabajo(texto, t, plat)
    # Versión para clientes (clave de soporte)
    texto, n_env = env_pasos_marca(texto)
    texto, n_borrador = borrador_para_clientes(texto)
    for p in PASOS_SIN_ARTEFACTO_CLIENTES:
        texto = paso_sin_clientes(texto, p)
    for t in TRABAJOS_SIN_CLIENTES:
        texto = trabajo_sin_clientes(texto, t)
    if "secrets.PUNTODESK_CLAVE" not in texto:
        fallar("No pude pasar la clave de soporte al paso de marca.")
    FLUJO.write_text(texto, encoding="utf-8")
    CLIENTES_FLUJO.write_text(FLUJO_CLIENTES, encoding="utf-8")
    print(f"[preparar] versión para clientes: {n_env} paso(s) con la clave, {n_borrador} publicación(es) "
          f"al borrador privado, {CLIENTES_FLUJO.relative_to(RAIZ)}")
    print(f"[preparar] {FLUJO.relative_to(RAIZ)}: {insertados} paso(s) de marca, {nombre}.app, "
          f"instaladores {archivo}-*, solo Windows/Mac/Android")

    if NOCTURNO.exists():
        n = NOCTURNO.read_text(encoding="utf-8")
        n = re.sub(r"\n  schedule:\n(    .*\n)+", "\n", n)
        if "permissions:" not in n:
            n = n.replace("  run-flutter-nightly-build:\n", "  run-flutter-nightly-build:\n    permissions:\n      contents: write\n", 1)
        if "plataformas" not in n:
            n = n.replace(
                "  workflow_dispatch:\n",
                "  workflow_dispatch:\n"
                "    inputs:\n"
                "      plataformas:\n"
                "        description: Qué compilar\n"
                "        type: choice\n"
                "        default: todas\n"
                "        options: [todas, windows, mac, android]\n", 1)
            n = n.replace('      upload-tag: "nightly"\n', '      upload-tag: "nightly"\n      plataformas: ${{ inputs.plataformas || \'todas\' }}\n', 1)
            if "plataformas: ${{" not in n:
                fallar("No pude pasar «plataformas» desde flutter-nightly.yml.")
        NOCTURNO.write_text(n, encoding="utf-8")
        print(f"[preparar] {NOCTURNO.relative_to(RAIZ)}: sin compilación automática, con permiso para publicar")

    # RustDesk ignora todos los .png; los íconos de la marca tienen que subirse.
    ignorar = RAIZ / ".gitignore"
    if ignorar.exists() and "!marca/*.png" not in ignorar.read_text(encoding="utf-8"):
        with ignorar.open("a", encoding="utf-8") as f:
            f.write("\n# Íconos de la marca PuntoDesk\n!marca/*.png\n")
        print("[preparar] .gitignore: los íconos de marca/ ya se suben")

    for f in FLUJOS_QUITAR:
        if (FLUJOS / f).exists():
            (FLUJOS / f).unlink()
            print(f"[preparar] quitado .github/workflows/{f}")

    print("\nAhora:  git add -A && git commit -m \"Marca propia\" && git push")


if __name__ == "__main__":
    main()
