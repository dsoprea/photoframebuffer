#!/bin/bash -ex

# env -u WAYLAND_DISPLAY -u XDG_SESSION_TYPE DISPLAY=:99

unset WAYLAND_DISPLAY
unset XDG_SESSION_TYPE

export DISPLAY=:99

x11vnc \
    -display :99 \
    -rfbport 5900 \
    -forever \
    -shared

