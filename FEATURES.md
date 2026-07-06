# Features

## Commands

| Command | Description |
|---|---|
| `pfb_show <device> <image>` | Display a single image |
| `pfb_slideshow <device> <source> [--filter PATTERN] [--time SECONDS] [--root PATH] [--random]` | Slideshow from a directory or file list |

## Image display

- Images are scaled to fit the framebuffer while preserving aspect ratio, centered on a black background.
- Orientation is corrected from the EXIF Orientation tag (1–8) before scaling.
- Slideshow mode draws a footer gutter with filename, camera model, and capture time (EXIF, or file mtime with an `(MTIME)` suffix when EXIF has no timestamp).

## Slideshow controls

- Images advance automatically after `--time` seconds (default 300).
- Left/right arrow keys move to the previous/next image.
- Escape clears the screen and exits.
- The console cursor is hidden while the slideshow runs and restored on exit.
- The list loops indefinitely; with `--random`, the list is reshuffled at each loop.
