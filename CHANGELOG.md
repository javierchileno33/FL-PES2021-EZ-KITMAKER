# Changelog

## 0.0.22
- **Kits of clubs with no number font get one.** The game's fake (unlicensed) clubs, e.g. Ceres Negros (id 200, renamed Atletico Colina), have no `_back` / `_leg` / `_name` textures, so a kit saved for them in PES KitLab had no name and no number on the back (and `config.txt` had no `BackNumbersFile` / `LegNumbersFile` / `NameFontFile`). When neither the new kit nor the club's own kits have them, saving now copies a default set from another club of the game (Arsenal first, else the first club that has all three) and writes the three lines. Change it afterwards with the font injector (Numbers tab). Reading a club's own numbers also follows the shared league sets of the game. Not verified in game.

## 0.0.21
- **PES KitLab opens a team's real kit by default.** In the Kits list the main (green) button of a club that has kits in the game is now *Edit game kit*: it loads the real texture (sponsors, maker logos, design). *Create kits* (now second) makes a new plain set in the team colours and, when saved, replaces the real kits in the game; that is what happened with Anderlecht in PES 2021 (only base colour + crest). The PES 2021 kit textures themselves are read fine (BC7, alpha = shading).

## 0.0.20
- **PES KitLab opens the game selected here.** KitLab keeps its own game folder in `KitCreatorData\\settings.json` and reopened whatever it had last (Football Life), ignoring a PES 2021 selected in the Manual window. Opening KitLab now writes the selected game's folder into that file first (other settings are kept).

## 0.0.19
- **PES 2021 support: kits go to the folder its Kitserver reads.** Football Life's `kits.lua` reads `content\\kits`; a plain PES 2021 with juce's Kitserver module (`kserv.lua`) reads `content\\kit-server` (same map.txt + `<team>\\<kit>\\config.txt` layout). The installer now picks `content\\kit-server` when that folder or `modules\\kserv.lua` exists and `content\\kits` does not; everything else is unchanged. Not verified in the game yet.

## 0.0.18
- **PES KitLab, Numbers tab, Printing > Letters and numbers: new option "Import (font, no install needed)".** Import a TTF/OTF/WOFF file and the letters and numbers are drawn with it; the font does not have to be installed on the PC. The font file is stored inside the project and in the exported `.kitlab`, so it travels with the team (and opening that file elsewhere no longer reports the font as missing); the exported kit already carries the drawn textures. Glyphs keep their own proportions (one scale and one baseline for all, squeezed sideways only when wider than the game's glyph box) instead of being stretched to fill each box.
- The font list of the Numbers tab (and the other font selectors) is now a searchable list: type to filter.

## 0.0.17
- **PES KitLab, Texture view: export and import GIMP files (.xcf).** *Export XCF* saves the same two layers as the PSD (garment + "Edge guide"); *Import PNG / PSD / XCF* reads it back. Reading an .xcf is done by GIMP 3 itself (it must be installed; it takes a few seconds): the guide layer and hidden layers are left out.

## 0.0.16
- **PES KitLab, Shorts and Socks: put a layer on one leg only.** Every layer of these tabs (images, shapes, text) has two new options, *Left leg only* and *Right leg only* (left = the player's left). The logos of the Logos tab already had their own leg selector.

## 0.0.15
- **A kit deleted in PES KitLab is also removed from the game** for original clubs (4th and later): its definition, colours and loose textures go, so it no longer shows up. Runs with the other registration while this window is open.

## 0.0.14
- **PES KitLab, *This part only*: *Export PSD*.** A Photoshop file with the garment on one layer and the edge names on another. Delete or hide the *Edge guide* layer and *Import PNG* now also takes the PSD back (hidden layers and *Edge guide* are left out; the rest is flattened).

## 0.0.13
- **PES KitLab, *This part only* on the shirt: the short sleeves sit closer to the torso** (and the edge guide follows them).

## 0.0.12
- **PES KitLab exports in English**: the exported PNGs of a garment are `_shirt`, `_shorts` and `_socks`, plus `teams.csv`, `competitions.kcpack`, `screen.psd` and `README.txt`, and the folder and file dialogs follow the app's language.

## 0.0.11
- **PES KitLab, names with *PC font* come out right.** Letters from O to Z were garbled in the preview, and in the exported name texture, on teams whose original name file is 1024 × 256 (most of the game's). Save the kit again to fix one already sent to the game.

## 0.0.10
- **PES KitLab, *Texture* view: *Edge guide* button.** Names each edge and area (shoulder, cuff, underarm, waist, seams, front and back) on top of the picture. It is never part of the texture, the exported PNG or the game. Follows 0.9.0: the numbering is now 0.0.10, 0.0.11 and so on.

## 0.9.0
- **PES KitLab, *Texture* view on the *Shirt*, *Shorts* and *Socks* tabs shows only that garment.** On *Shirt* the short sleeves are placed where the socks are. *Export PNG* saves that view, you edit it in Photoshop and *Import PNG* brings it back in the same layout. *Full texture* shows everything as before.

## 0.8.1
- **PES KitLab shows the goalkeeper kits again** on clubs whose kit-server folder only had player kits (for example after adding a 4th kit). Goalkeeper kits start from the game's own image, also in projects already saved.

## 0.8.0
- **Kits saved in PES KitLab are registered in the game right away** (a 5th kit, new clubs), without closing KitLab. The EZ KITMAKER window has to stay open.

## 0.7.1
- **5th kit and beyond on original clubs** (up to the 9th): the program now defines them in the game, also for kits sent from PES KitLab, when KitLab is closed. The 5th is not yet confirmed in a match.

## 0.7.0
- **PES KitLab, *Automatic…*: separate *Shirt*, *Shorts* and *Socks* tabs**, each with its own photo and sliders. Shorts take a front photo (back optional), socks a photo of one sock or the pair. Making the shirt keeps the shorts and socks already made from photos.

## 0.6.0
- **PES KitLab, *Automatic…*: the shirt can be adjusted again later.** The photo and the slider positions are saved with the kit, so reopening the window shows them; moving a slider only repaints the shirt and keeps what was edited since. Kits made from a photo before this version need the photo chosen once more.

## 0.5.0
- **PES KitLab, *Kits* screen: red *Don't continue editing* button** next to *Continue editing*. It closes the project without deleting anything; *Reopen project* (in the team list) brings it back, and saving the team again does too.

## 0.4.1
- **PES KitLab: the texts still in Portuguese are now in English (and Spanish)**: editor options, tooltips, notices, competition names and error messages.

## 0.4.0
- **PES KitLab: *Save* also sends the team to the game**, no need to import it from the *Kits* screen. If sending fails, the work stays saved and the message says why. The automatic periodic save does not touch the game.

## 0.3.0
- **Fit the shirt photo**: *Automatic…* now has width, height, up/down and left/right sliders, and starts a bit narrower (85 %) because a shirt wraps around the body. The result goes straight onto the kit, so the 3D view shows it; *Cancel* restores the old one.
- **The old *Full auto* window is removed** (it painted sleeves and shorts in the wrong places). The program now opens directly on PES KitLab and its tools.

## 0.2.0
- **Auto kit maker inside PES KitLab**: open a kit, *General* tab, **Auto…**. It makes the kit from the crest colours (with *Another design*) or paints the shirt and sleeves from a front photo on a plain background (back photo optional). It uses KitLab's texture map, measured on the game's models, so short sleeves and shorts end up where the preview shows them. *Full auto* in EZ KITMAKER still uses the old map: prefer the one in KitLab.

## 0.1.2
- **Adding a 4th kit to an original club of the game** no longer takes the place of the 3rd one: the club's own kits are copied from the game into its kit-server folder first.
- The new kit is also defined for the game (`UniformParameter.bin` / `UniColor.bin`), so it shows up in the kit selection. The club's original definitions are not changed.
- Closing PES KitLab (and *Fix kits*) repairs clubs left that way by older versions.

## 0.1.1
- **Ko-fi button** in the top-right corner of EZ KITMAKER (on the first screen and in the Full auto and Manual windows; the embedded PES KitLab window is unchanged): opens https://ko-fi.com/javierchileno33 in the browser.

## 0.1.0
- **FL / PES 2021 Kit Generator is now EZ KITMAKER** and the version counter restarts at 0.1.0 (last Kit Generator build was 0.4.5; every entry below is the history before the rename). The exe is `EZ.KITMAKER.<version>.exe` and releases use the tag `ez-v<version>` (old `v0.x` tags are the pre-rename Kit Generator builds). The data folder `%APPDATA%\FLKitGenerator` (undo history, PES KitLab) and the `# FL Kit Generator` markers in `map.txt` keep their names, so Undo and kits installed before keep working. No functional changes.

## 0.4.5
- **Shirts with only a front photo get a back built from it**: the shirt's own pattern without logos or sponsors (hoops, plain and vertical stripes are rebuilt well; diagonal or graphic patterns are only approximated). The Photo workshop has a **"No back photo:"** selector (pattern from the front / plain colour / copy of the front); loading photos in Full auto uses the pattern. The name and number are not drawn on the back (they come from the font textures); back sponsors can be added in the Photo workshop with a *Back sponsor* landmark and a back photo, or in PES KitLab.

## 0.4.4
- **Refine in PES KitLab opens the new kit**: PES KitLab keeps its own saved copy of every club it has worked on, and opened that older copy instead of the kit just installed. After installing, the button now offers to move that older saved copy aside (to `KitCreatorData\\_replaced`, nothing is deleted) so KitLab reads the freshly installed kit. If you answer No to the install question, KitLab opens as before.

## 0.4.3
- Photo workshop: **left / right are now as you see them** (screen sides): the sleeve sets are "Left sleeve (screen left)" and "Right sleeve (screen right)", and the hint says so. The counter said 26 points; it is 36.
- Photo workshop: clicking a photo point when no photo has the role of that landmark's side used to do nothing silently; it now says which role is missing. **Full boundary points marking** only adds the points of the sides you have photos for (front / back), so every added point can be marked.

## 0.4.2
- Full auto: new **REFINE IN PES KITLAB...** button. It offers to install the current kit first, opens PES KitLab (Manual editor) and tells you which club and slot to pick; when KitLab closes, new clubs are registered for the kit-server. KitLab has no command line to open a given team, so the club is picked there by hand.

## 0.4.1
- Full auto no longer edits the **name and number** (typography, position, size, chest number): the controls are gone so that this is always done in Manual (PES KitLab, *Numbers* tab). The kit is still installed with the club's current name/number fonts (or those of its other slots).
- Manual: the **Blender** buttons (paint in Blender, open a PNG in Blender, install the Blender PNG) were removed. Fix kits of new clubs, Undo, UV test kit and Open kits folder stay.

## 0.4.0
- Full auto: **separate colours for sleeves, collar + cuffs, shorts, shorts trim and socks** (they follow the main colours until you change them).
- Full auto: the **up arrow now moves the name / back number / chest number up** (config.txt grows downwards; the boxes were reversed).
- Full auto: **"Number on the chest (front)"** checkbox (off writes ChestNumberSize=0).
- Full auto: **refine by hand**: export the kit as PNG, edit it anywhere, load the edited PNG back as the kit.
- Installing a kit without chosen fonts now **borrows the name/number textures of the club's other slots** (p1 first); before, such a slot (e.g. a 4th kit) showed no names or numbers in game.
- Name size is capped at 20 by the game's config.txt: bigger lettering needs larger glyphs in the name texture itself (not done).

## 0.3.4
- Kits generated from photos / the crest no longer get a patch of the shirt colour on the shorts: the game's shorts use more of the texture than the two marked rectangles, so the whole lower side strips are now filled with the shorts colour (seen on Temuco's 4th kit, green patch on white shorts).

## 0.3.3
- **Fix for the game crashing (and a black kit) when picking an installed kit**: Kit Generator wrote kits as a single uncompressed texture (FTEX v2.04), unlike the ones the game loads (v2.03, block-compressed, full mip chain). Installs now write DXT5 with all mips and the same header as PES KitLab's export (`kitgen/ftexgame.py`), and "Fix kits of new clubs" re-encodes kits already installed in the old format. From the game's crash log of the 4th Temuco kit (c0000005 in msvcrt); not yet confirmed in game.
- PES KitLab: the "Different world: kits with outdated IDs" pop-up no longer lists folders named `<teamId>_<Name>` (made by Misc. Editor / MEGA EDITOR) when map.txt already gives that id to the folder; the team name is compared without the id prefix.

## 0.3.2
- "Fix kits of new clubs" now also completes kits that lack their number/name textures (`_back`, `_leg`, `_name`...), copying the club's own from its first complete slot: a p4 exported without them showed black in game. It then re-registers those slots. Not verified in game (the cause of the black 4th kit is inferred from sider.log: p1-p3 had these textures, p4 had only the kit).

## 0.3.1
- **4th kit of a new club now shows in game's menu**: UniColor.bin (the kit count the selection menus use) ignored the `4th` kind (and `GK2nd`), so a club with a p4 folder showed only 3 kits. They are now written (4th = code 3, GK2nd = 17: same pattern as the verified codes, not yet checked in game). "Fix kits of new clubs" also adds the missing kinds (p4/g2...) to clubs that were already registered, keeping their existing entries. Undo works as before.

## 0.3.0
- **Manual mode is now PES KitLab** (by bacoinz, PolyForm Noncommercial 1.0.0), bundled in the exe: layers, the game's 3D model, designs, 133 collars, numbers and export to the Kitserver. English by default, with its language selector. This edition (`kitlab/`) only changes the default language and turns off the update check against the original repository.
- Manual keeps what PES KitLab does not have: **paint in Blender** (the club's kit or a PNG) and install the painted PNG, **Fix kits of new clubs**, **Undo an install**, **UV test kit**.
- The old manual designer was removed; its photo-to-kit is part of Full auto, which is unchanged.
- Fixes in the PES KitLab edition: clubs injected by Misc. Editor / MEGA EDITOR (folder FLOTPE) are filed under their country instead of a "FLOTPE" league; kits exported for teams whose `map.txt` row comes from a pack (GigaPack...) now switch that row off (reversibly), so the edit really reaches the game; closing PES KitLab registers new clubs in UniformParameter.bin automatically.
- Photo workshop (Full auto): **FULL BOUNDARY POINTS MARKING** adds every boundary point (both sleeves, collar, front and back of the shirt: 36) and walks you through them one by one, with a counter. Clicking a photo in the list shows the 3D model of its role (front or back) and brings up its landmarks; picking a landmark selects the photo of its side, so the 3D model, the photo and the landmarks always agree. The back of the shirt has its own 10 outline points.
- `THIRD_PARTY.md` and the README credit PES KitLab and its licence.
## 0.2.6
- Photo workshop: the sleeve and collar boundary points can now be clicked on the 3D shirt as well as on the photo (before, a click on the 3D shirt did nothing and it looked as if the points could not be placed). Only the photo click is needed for them; the 3D click just shows which part it is.
- The button is now **Add boundary points...** and the empty-state hint explains the steps.

## 0.2.5
- Photo workshop: **Boundary points...** presets that delimit each zone: 6 per sleeve (top: shoulder seam / middle / cuff, bottom: armpit / middle / cuff), 4 for the collar (two high, two low) and 10 for the shirt outline (neck, shoulders, armpits, side seams, hem). Sleeves and collar are cut exactly between their points and flattened to their UV regions; the 10 shirt points also fit the photo to the 3D model. Sleeve and collar points are marked on the photo only; after each point the next one is selected.

## 0.2.4
- Photo workshop: the left view is now the **3D shirt model of the game** (front / back, same pose as a product photo) instead of a flat blank shirt. Mark landmarks (banner = rectangle, logo = point) on the 3D shirt and on the photo.
- The photo is projected onto the 3D model and unwrapped to the kit UV. The torso is a half cylinder in the UV, so a flat photo can no longer just be stretched: chest sponsors (e.g. "rosen") and crests now keep their size and position, also without landmarks.

## 0.2.3
- Full auto: **Photo workshop**. Add several photos and say which is Front, which is Back and which to ignore. Add landmarks (Sponsor, Maker mark, Crest, back sponsor, or custom), each a *banner* (drag a rectangle) or a *logo* (click a point). Mark each on a blank shirt and on the photo: the photo is scaled and shifted to match (least squares in x and y) and banners are cut out and pasted exactly into their rectangle. With no landmarks it uses the automatic fit of 0.2.2.

## 0.2.2
- Kit from photos is measured from the shirt silhouette: the body (without sleeves) fills the front/back UV, so logos like a big chest sponsor keep the photo's proportions instead of coming out too wide.
- Sleeves are cut out of the photo, straightened along their axis and mapped to the sleeve UV regions (before: a rough strip of the photo).
- Socks and trim take the shirt's accent colour (e.g. green for a green/white hooped shirt).

## 0.2.1
- Full auto: choosing a club now shows its **current kit as in game** (Kitserver or game texture, with its config.txt values) instead of a plain generated one. Switch between "current kit", "generate from crest colours" and "from photos".
- Full auto: load a jersey photo (front) and optionally a second one (back) to generate the kit from them.

## 0.2.0
- The program now opens with two buttons: **Full auto** and **Manual** (Manual = the designer of 0.1.0, unchanged).
- Full auto: pick a club and the kit is generated from its crest colours (home, away swapped, third dark, goalkeepers). Options: pattern (or random), colours, crest on/off, name and number **typography** (font textures borrowed from any club, with recolour), name position / size / curve / stretch, back number position / size / spacing, chest number, shorts number. "All slots" installs home, away, third and GK in one go, with the same backup and undo as Manual.
- The placement preview over the back of the kit is approximate (the real glyphs come from the game's font textures).

## 0.1.0
First version: standalone kit maker for SP Football Life 2027 and PES 2021 (split out of FL: OTPE).
- Finds the game and its Sider folder on every drive (same detection as the AI Face Generator), or Browse.
- Club list from the game database (Sider livecpk + CPKs), with the club crest.
- Designer: shirt / second colour, 15 patterns (stripes, pinstripes, hoops, halves, quarters, sash, diagonal, chevron, chest band, centre stripe, checkers, side panels, yoke, gradient), sleeves and cuffs, collar, shorts and hem, socks.
- Crest (the club's game crest or a PNG), sponsor and brand logo, with position and size.
- Numbers and name: font textures taken from the club or another club, optional recolour (fill / outline); config.txt positions and sizes.
- Or start from the club's current kit, an imported PNG / FTEX, a jersey photo or the UV test kit, and add logos on top.
- 3D preview (drag to turn), 2D front/back, and painting in the installed Blender 4.x/5.x (nothing is downloaded).
- Install to `SiderAddons\content\kits\FLOTPE\<tid>_<name>\<slot>` (ASCII folder, order.ini, gk_order.ini, map.txt), keeping the club's other kits.
- New clubs are registered in UniformParameter.bin / UniColor.bin (otherwise kits.lua calls them "unlicensed"), in the same livecpk folders FL: OTPE and MEGA EDITOR use.
- Every install is backed up and can be undone (Undo an install...).
