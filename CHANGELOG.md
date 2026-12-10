# Changelog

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
