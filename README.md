# htmlshot

Render HTML to exact-size PNGs and PDFs with the Chrome you already have.
One Python file, no dependencies, no npm, no Puppeteer.

```bash
htmlshot card.html --preset og                  # 1200x630 PNG
htmlshot card.html --size 1080x1080 -o sq.png
htmlshot deck.html --pdf                        # respects your CSS @page size
htmlshot pages/*.html --preset og --outdir out/
htmlshot icon.html --icons                      # 16→512 favicon + app icon set
```

## Why this exists

Headless Chrome writes the output file and then **does not exit**.

That leaves two obvious approaches, both broken:

- **Wait for the process** → your script hangs forever.
- **Kill it as soon as the file appears** → multi-page PDFs come out truncated, because
  Chrome is still writing. An 11-page deck silently becomes 8 pages.

htmlshot waits until the file **size stops changing**, then stops Chrome. It also gives every
run its own profile directory, so parallel renders don't deadlock on a shared profile lock —
another failure that looks like a hang.

Both of those cost me a real afternoon. This is that afternoon, packaged.

## Presets

| Preset | Size | For |
|---|---|---|
| `og` | 1200×630 | Open Graph / `summary_large_image` |
| `x-header` | 1500×500 | X header |
| `linkedin` | 1584×396 | LinkedIn banner |
| `yt-thumb` | 1280×720 | YouTube thumbnail |
| `square` | 1080×1080 | Square social |
| `story` | 1080×1920 | Story / Reel |
| `wide` | 1920×1080 | Slides, wallpapers |
| `readme` | 1280×640 | GitHub social preview |

`htmlshot --list-presets` prints these plus the PDF page sizes.

## Options worth knowing

| Flag | Does |
|---|---|
| `--scale 2` | Retina output — `--size 400x400 --scale 2` gives an 800×800 file |
| `--wait 6000` | Virtual time budget in ms before capture, for fonts and web content |
| `--icons` | Renders 16, 32, 48, 64, 128, 180, 192, 256, 512 px from one file |
| `--pdf` | PDF instead of PNG; page size comes from your CSS `@page` |
| `--chrome PATH` | Point at a specific binary (or set `HTMLSHOT_CHROME`) |
| `-q` | Quiet; exit code still reports success |

Chrome, Chromium and Edge are found automatically on macOS, Linux and Windows.

## PDF page size

Set it in the document, where it belongs:

```css
@page { size: 297mm 167mm; margin: 0; }   /* true 16:9 slide */
@page { size: A4; margin: 14mm; }         /* document */
```

Verified: an 11-slide deck renders as 11 pages at exactly 841.92 × 473.04 pt.

## Exit codes

`0` if every render produced a non-empty file, `1` otherwise — so it works in CI:

```yaml
- run: python3 htmlshot.py og/*.html --preset og --outdir dist/og --quiet
```

## Related

- [theme-contrast](https://github.com/notgabriels-sys/theme-contrast) — check colour themes against WCAG floors
- [50 dark themes for Claude Code](https://github.com/notgabriels-sys/claude-code-50-dark-themes) — free, MIT
- [Live template demos](https://notgabriels-sys.github.io/dark-templates-demo/)

## Licence

MIT.

---

## Gabriel Tools + Code

Part of Gabriel García Alonso's public tool/product ecosystem. Browse the master catalog for related audio tools, repositories, Hologram People soundware, and services:

[Gabriel Tools + Code](https://gabriel-tools-and-code.notgabriels960914.chatgpt.site/)
