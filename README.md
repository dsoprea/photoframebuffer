# Overview

This is a Python tool that displays photos directly to a Framebuffer device in
Linux. It can be used to directly drive a photoframe without needing to install
a graphical environment.

This has been used to stably drive a screen from a Raspberry Pi Zero 2 W over a
long period of time (with swap enabled).


# Example Usages

Drive from a folder of images:

```
pfb_slideshow /dev/fb0 /images >/dev/null
```

Displays randomized images from a text file with a list of relative file-paths and a display time of five minutes:

```
pfb_slideshow /dev/fb0 /frame/images.txt --root /frame --time 300 --random >/dev/null
```

We add the redirections to /dev/null because it's the most elegant way of
suppressing erroneous text verbosity that might write into the displayed image.


# Example Screenshot

![Screenshot](asset/example1.jpg)


# Install

Install the shared framebuffer library and this project:

```
./script/install.sh
```

Framebuffer pixel encoding: `vendor/framebuffer` (`framebuffer` in `src/framebuffer/`, distribution `linux-framebuffer`). Image load and display: `vendor/fbkit` (`fbk` in `src/fbk/`). Linux `/dev/fb*`: `vendor/framebuffer` (`framebuffer.linux_backend.LinuxFramebufferBackend`).

# Features

## Commands

- `pfb_show <device> <image>` — display a single image
- `pfb_slideshow <device> <source> [--filter PATTERN] [--time SECONDS] [--root PATH] [--random]` — slideshow from a directory or a text file with one image path per line

## Image display

- Scales images to fit the framebuffer while preserving aspect ratio, centered on a black background
- Corrects orientation from the EXIF Orientation tag (1–8) before scaling
- Prints a footer gutter during slideshows with filename, EXIF camera model, and capture time (or file mtime with an `(MTIME)` suffix when EXIF has no timestamp)

## Slideshow

- `<source>` is either a directory or a text file listing image paths (absolute or relative; use `--root` to resolve relative paths from a file list)
- Optional `--filter` applies an fnmatch pattern to filenames (e.g. `*.jpg`)
- Images advance automatically after `--time` seconds (default: 300)
- Press left/right arrow keys to move to the previous or next image
- Press Escape to clear the screen and exit
- Disables VT screen blanking and hides the console text cursor while the slideshow runs (restored on exit); redraws periodically so the console does not blank the framebuffer on the same VT (redirect stderr for status logs, e.g. `2>~/pfb.log`)
- Plays in a loop; with `--random`, the list is reshuffled at the start of each loop

## Automatically Starting At Boot

The easiest way of configuring the project to automatically run at system start is to set TTY1 to autologin and call the photoframe from the shell startup script (e.g. .bashrc). The method to do this will depend on your distribution.
