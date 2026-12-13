# Zient OS image build.
#
#   make check    run every check that does not need root or the network
#   make messages recompile the .po catalogues into the .mo files the image ships
#   make summary  show what mkosi parsed out of this directory
#   make image    build the disk image (needs root or unprivileged userns)
#   make live     build the live/installer filesystem instead
#   make clean    drop mkosi's outputs and caches

MKOSI ?= mkosi

.PHONY: check messages summary image live clean

check:
	./tests/run.sh

messages:
	./tools/po2mo.py locale/*/LC_MESSAGES/*.po -o mkosi.extra/usr/share/locale

summary:
	$(MKOSI) summary

image:
	$(MKOSI) build

live:
	$(MKOSI) --profile=live build

clean:
	$(MKOSI) -f clean
