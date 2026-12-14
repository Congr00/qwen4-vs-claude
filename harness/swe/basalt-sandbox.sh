#!/bin/bash
# Piaskownica Basalt: bez sieci, / tylko do odczytu, zapis tylko w /mnt/SSD1/basalt-test, /home ukryty.
T=/mnt/SSD1/basalt-test
mkdir -p $T/home
exec bwrap --ro-bind / / --dev-bind /dev /dev --proc /proc \
  --tmpfs /home --tmpfs /tmp \
  --bind $T $T \
  --unshare-net --unshare-pid --unshare-ipc --unshare-uts --die-with-parent \
  --setenv HOME $T/home --setenv PYTHONPATH $T/pydeps \
  --setenv LD_LIBRARY_PATH /opt/cuda/lib64 \
  --setenv PATH $T/engine/basalt-rtx40-v0.3.6-linux-x64/bin:/opt/cuda/bin:/usr/bin:/bin \
  --chdir $T/engine/basalt-rtx40-v0.3.6-linux-x64 \
  "$@"
