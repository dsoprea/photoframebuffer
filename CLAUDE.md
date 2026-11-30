# photoframebuffer

Python package for displaying images on a Linux framebuffer device.

## Packages

| Package | Path | Role |
|---|---|---|
| `linux-framebuffer` | `vendor/framebuffer/` | `framebuffer` package (`src/framebuffer/`, module `framebuffer.fb`) |
| `loadframebuffer` | `vendor/image/` | `lfb.image`, `lfb.gutter`, `lfb.helper` (`src/lfb/`) |
| `photoframebuffer` | `src/pfb/` | Console slideshow and show scripts (`pfb/entrypoints/`) |
| Raspberry Pi backend | `vendor/framebuffer/` | `framebuffer.external.raspberry_pi.libpyfb`, `framebuffer.adapter.LibpyfbFramebufferBackend` |

## Script Argument Style

Required parameters are positional arguments. Optional flags use `--flag` style.

---

## Script Output Style

Print labels and values with a plain colon and single space — no padding to align
columns (e.g. `"Position: {:.4f} in"`, not `"Position      : {:.4f} in"`).

Scripts that display multi-row tabular data (e.g. `settings_list`) use dynamic
column widths so that columns align across rows. Header and separator rows are
included.

---

## Import Style

All imports use `import X` or `import X.Y` — never `from X import Y`. Reference
symbols by their full dotted path (e.g. `tigerstop.adapter.TigerStop`,
`unittest.mock.patch`).

`__init__.py` files are empty — no re-exports, no code.

---

## Scripts

| Command | Description |
|---|---|
| `pfb_show <device> <image>` | Display a single image |
| `pfb_slideshow <device> <source> [--filter PATTERN] [--time SECONDS] [--root PATH] [--random] [--mappings-filepath FILEPATH] [--write-current-to-filepath FILEPATH]` | Slideshow from a directory or file list |

`<source>` for `pfb_slideshow` is either a directory path or a text file with one image path per line.

During a slideshow, a footer gutter shows the filename and, when present in EXIF, camera model and capture time. The console text cursor is hidden while the slideshow runs (VT-style tty) and restored on exit. Escape quits after clearing the framebuffer. The left arrow key goes to the previous image and the right arrow key skips to the next. Images also advance automatically after `--time` seconds with no key press.

The slideshow loops indefinitely. When the list is exhausted it restarts from the beginning; if `--random` was given the list is reshuffled before each loop.

`--mappings-filepath` loads a JSON object mapping each original filename to its current filename (lookup uses only the displayed image basename). With `--write-current-to-filepath`, after each successfully displayed image the slideshow writes the mapped original name for that basename to the given file (an empty file when the name is not in the mappings). `--write-current-to-filepath` requires `--mappings-filepath`.

## Conventions

- All console script entry points live in `src/pfb/entrypoints/`
- Construct `framebuffer.adapter.LibpyfbFramebufferBackend(device)` and pass it to `framebuffer.fb.Framebuffer`; show images with `lfb.helper.display_image`
- Every logical block of code must have a comment

## Tests

```
./script/test.sh
```

Or:

```
cd vendor/framebuffer && python -m unittest discover -v tests/
cd ../image && python -m unittest discover -v tests/
cd ../.. && python -m unittest discover -v tests/
```

Framebuffer encoding tests: `vendor/framebuffer/tests/`. Image/gutter/helper tests: `vendor/image/tests/`. CLI tests: `tests/`.

## Install

```
./script/install.sh
```

Or install the vendor library first, then the app:

```
pip install -e vendor/framebuffer
pip install -e vendor/image
pip install -e .
```

`pyproject.toml` explicitly lists packages under `[tool.setuptools]`:

```toml
[tool.setuptools]
package-dir = {"" = "src"}
packages = ["pfb", "pfb.entrypoints"]
```

`photoframebuffer` depends on `linux-framebuffer` and `loadframebuffer` via editable paths under `vendor/`.

## Dependencies

- Pillow
- numpy
- linux-framebuffer (`vendor/framebuffer`)
- loadframebuffer (`vendor/image`)