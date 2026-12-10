# FL / PES 2021 Kit Generator

Creador de camisetas para **SP Football Life 2027** y **PES 2021** (Sider Kitserver). Programa independiente, separado de FL: OTPE (ahora Misc. Editor), con la misma lógica que el AI Face Generator.

## Descarga

Bajar el último `FL.Kit.Generator.<versión>.exe` de [Releases](../../releases/latest) y ejecutarlo. No necesita instalación.

## Dos modos

Al abrir el programa se elige:

- **Full auto**: eliges el club y se genera el kit con los colores del escudo (o con su kit actual como se ve en el juego, o desde fotos). Opciones: patrón, tipografía de letras y números (la fuente de cualquier club, con recolor), ubicación del nombre y de los números, *Photo workshop* (fotos de frente y espalda, puntos de referencia sobre el modelo 3D y puntos de delimitación de mangas, cuello y camiseta), instalar los 4 slots de una vez.
- **Manual**: abre **PES KitLab** (editor completo con capas, modelo 3D del juego, diseños, 133 cuellos, números y exportación al Kitserver; autor: bacoinz, ver más abajo) y conserva las herramientas que PES KitLab no tiene: **pintar en Blender** (con el Blender instalado, 4.x / 5.x; no se descarga nada) e instalar el PNG pintado, **Fix kits of new clubs**, **Undo an install**, kit de prueba UV.

En ambos: detecta el juego (Football Life o PES 2021) y su Sider en todos los discos; instala en `SiderAddons\content\kits\FLOTPE\<tid>_<nombre>\<slot>\` (`.ftex`, `config.txt`, `order.ini`, `gk_order.ini`, `map.txt`) conservando los otros kits del club. Los clubes nuevos se registran en `UniformParameter.bin` / `UniColor.bin`; sin eso `kits.lua` dice *"the team is unlicensed"*. Cada instalación guarda antes una copia de lo que toca (`%APPDATA%\FLKitGenerator\history`) y se puede deshacer.

PES KitLab se copia al primer uso a `%APPDATA%\FLKitGenerator\kitlab` y guarda sus datos ahí (`KitCreatorData`). Está en inglés por defecto; el selector de idioma está en su *Settings*.

## Créditos y licencias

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
