# FL / PES 2021 Kit Generator

Creador de camisetas para **SP Football Life 2027** y **PES 2021** (Sider Kitserver). Programa independiente, separado de FL: OTPE (ahora Misc. Editor), con la misma lógica que el AI Face Generator.

## Descarga

Bajar el último `FL.Kit.Generator.<versión>.exe` de [Releases](../../releases/latest) y ejecutarlo. No necesita instalación.

## Qué hace

1. **Detecta el juego** (Football Life o PES 2021) y su carpeta de Sider en todos los discos. Si no lo encuentra: *Browse...*.
2. **Elegir club y slot** (`p1` local, `p2` visita, `p3`, `p4`, `g1`, `g2` arquero).
3. **Diseñar**:
   - colores de camiseta, segundo color, mangas, puños, cuello, short, ribete y medias;
   - 15 patrones: rayas, rayas finas, aros, mitades, cuartos, banda, diagonales, chevron, franja en el pecho, franja central, cuadros, paneles laterales, canesú y degradado;
   - escudo del club (el del juego o un PNG), sponsor y logo de marca, con posición y tamaño;
   - números y nombre: la fuente se toma del club u otro club y se puede recolorear (relleno y borde); posiciones y tamaños del `config.txt`;
   - o partir del kit actual del club, de un PNG / FTEX, de una foto de camiseta o del kit de prueba UV, y agregarle logos.
4. **Vista previa** 3D (arrastrar para girar) o 2D frente/espalda, y **Open in Blender** para pintar en 3D con el Blender instalado (4.x / 5.x; no se descarga nada).
5. **INSTALL KIT**: escribe `SiderAddons\content\kits\FLOTPE\<tid>_<nombre>\<slot>\` (`.ftex`, `config.txt`, `order.ini`, `gk_order.ini`, `map.txt`) y conserva los otros kits del club. Los clubes nuevos se registran en `UniformParameter.bin` / `UniColor.bin`; sin eso `kits.lua` dice *"the team is unlicensed"* y el club sale con el kit genérico.
6. **Undo an install...**: cada instalación guarda antes una copia de todo lo que toca (en `%APPDATA%\FLKitGenerator\history`) y se puede deshacer.

*Fix kits of new clubs* registra de una vez todos los clubes con kits de Kitserver que no estén en `UniformParameter.bin`.

## Desarrollo

```
pip install -r requirements.txt
python app.py
python -m unittest discover -s tests -t .
```

El núcleo `kitgen/core/` (`backup`, `cpk`, `ftex`, `gamefiles`, `kits`, `kitreg`, `pesdb`, `uniparam`) es copia idéntica del de FL: OTPE y MEGA EDITOR (doc 10 de la base de conocimiento). Cada push a `main` compila el `.exe` y lo publica como última versión en Releases (versión en `VERSION`).
