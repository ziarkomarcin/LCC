# LCC Duo

Use the blue outer C (#0095FF), cyan inner C (#00F5FF) and white L (#FFFFFF) on midnight navy (#030718). Keep all three shapes together and preserve the aspect ratio.

| File stem | Use |
| --- | --- |
| logo | Transparent mark for dark backgrounds |
| mono | Transparent navy mark for light backgrounds |
| avatar | Square Telegram profile image with space for circular cropping |
| banner | README header with the full project name |

SVG files are editable masters. Use the PNG exports for consistent rendering. The banner subtitle uses DejaVu Sans Bold. To rebuild with librsvg from this directory, run the following in Fish.

```fish
for name in logo mono avatar banner
    rsvg-convert "$name.svg" -o "$name.png"
end
```
