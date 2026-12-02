# Features

## Commands

| Command | Description |
|---|---|
| `pfb_show <device> <image>` | Display a single image |
| `pfb_slideshow <device> <source> [--filter PATTERN] [--time SECONDS] [--root PATH] [--random] [--mappings-filepath FILEPATH] [--write-current-to-filepath FILEPATH]` | Slideshow from a directory or file list |

## Image display

- Images are scaled to fit the framebuffer while preserving aspect ratio, centered on a black background.
- Orientation is corrected from the EXIF Orientation tag (1–8) before scaling.
- Slideshow mode draws a footer gutter with filename, camera model, and capture time (EXIF, or file mtime with an `(MTIME)` suffix when EXIF has no timestamp).

## Slideshow controls

- Images advance automatically after `--time` seconds (default 300).
- Left/right arrow keys move to the previous/next image.
- Escape clears the screen and exits.
- VT screen blanking is disabled and the console cursor is hidden while the slideshow runs (restored on exit).
- While each image is shown, the framebuffer is redrawn every few seconds so the text console cannot leave a blank screen on the same VT; status lines are omitted on an interactive console TTY.
- The list loops indefinitely; with `--random`, the list is reshuffled at each loop.
- `--mappings-filepath` supplies a JSON map from original filename to current filename (lookup uses only the displayed image basename). With `--write-current-to-filepath`, each successfully displayed image updates that file with the mapped original name (empty when unmapped). `--write-current-to-filepath` requires `--mappings-filepath`.
