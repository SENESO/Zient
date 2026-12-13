# Zient OS image build.
#
#   make check    run every check that does not need root or the network
#   make summary  show what mkosi parsed out of this directory
#   make image    build the disk image (needs root or unprivileged userns)
#   make live     build the live/installer filesystem instead
#   make clean    drop mkosi's outputs and caches

MKOSI ?= mkosi

.PHONY: check summary image live clean

check:
	./tests/run.sh

summary:
	$(MKOSI) summary

image:
	$(MKOSI) build

live:
	$(MKOSI) --profile=live build

clean:
	$(MKOSI) -f clean
