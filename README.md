# EZ KITMAKER (formerly FL / PES 2021 Kit Generator)

Creador de camisetas para **SP Football Life 2027** y **PES 2021** (Sider Kitserver). Programa independiente, separado de FL: OTPE (ahora Misc. Editor), con la misma lógica que el AI Face Generator.

> **Incluye PES KitLab, de [bacoinz](https://github.com/bacoinz/PES-KitLab)** (editor de camisetas bajo licencia PolyForm Noncommercial 1.0.0, solo uso no comercial). Apóyalo en [Ko-fi](https://ko-fi.com/bacoinz) o únete a su [Discord](https://discord.gg/Y9vFzueQWw). EZ KITMAKER es gratis y no se vende.

## Descarga

Bajar el último `EZ.KITMAKER.<versión>.exe` de [Releases](../../releases/latest) y ejecutarlo. No necesita instalación.

## Cómo se usa

El programa abre **PES KitLab** (editor completo con capas, modelo 3D del juego, diseños, 133 cuellos, números y exportación al Kitserver; autor: bacoinz, ver más abajo) y conserva las herramientas que PES KitLab no tiene: **Fix kits of new clubs**, **Undo an install** y el kit de prueba UV.

**Kit automático**: en KitLab, abrir un equipo y un uniforme, pestaña *General* → **Automatic…**. Crea el kit con los colores del escudo o desde una foto de frente con fondo liso (la de espalda es opcional), con controles de ancho, alto y posición de la camiseta.

Detecta el juego (Football Life o PES 2021) y su Sider en todos los discos; instala en `SiderAddons\content\kits\FLOTPE\<tid>_<nombre>\<slot>\` (`.ftex`, `config.txt`, `order.ini`, `gk_order.ini`, `map.txt`) conservando los otros kits del club. Los clubes nuevos se registran en `UniformParameter.bin` / `UniColor.bin`; sin eso `kits.lua` dice *"the team is unlicensed"*. Cada instalación guarda antes una copia de lo que toca (`%APPDATA%\FLKitGenerator\history`) y se puede deshacer.

PES KitLab se copia al primer uso a `%APPDATA%\FLKitGenerator\kitlab` y guarda sus datos ahí (`KitCreatorData`). Está en inglés por defecto; el selector de idioma está en su *Settings*.

## Créditos y licencias

El botón Ko-fi de EZ KITMAKER apoya solo el desarrollo de esta herramienta (los cambios y el resto del programa); es voluntario y no desbloquea nada. El Ko-fi de PES KitLab es de bacoinz, enlazado arriba.

**PES KitLab** es de **bacoinz** ([repo original](https://github.com/bacoinz/PES-KitLab)) y se usa bajo la licencia [PolyForm Noncommercial 1.0.0](kitlab/LICENSE.md): **solo uso no comercial** (no se puede vender ni usar comercialmente). Required Notice: Copyright 2026 bacoinz (https://github.com/bacoinz/PES-KitLab). Esta edición (carpeta `kitlab/`) solo cambia el idioma por defecto a inglés y desactiva la búsqueda automática de versiones del repo original; ver `kitlab/FORK-NOTICE.md` y `THIRD_PARTY.md`.

## Desarrollo

```
pip install -r requirements.txt
python app.py
# PES KitLab (Tauri 2, Node 22 + Rust): cd kitlab && npm ci && npx tauri build --no-bundle
# luego FL_KITGEN_KITLAB=kitlab/src-tauri/target/release/pes-kit-creator.exe python app.py
python -m unittest discover -s tests -t .
```

El núcleo `kitgen/core/` (`backup`, `cpk`, `ftex`, `gamefiles`, `kits`, `kitreg`, `pesdb`, `uniparam`) es copia idéntica del de FL: OTPE y MEGA EDITOR (doc 10 de la base de conocimiento). Cada push a `main` compila el `.exe` y lo publica como última versión en Releases (versión en `VERSION`).
