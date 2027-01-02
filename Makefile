SHELL := /bin/bash
BLOOD ?= blood
ARGS ?=
TICKS ?= 480
SLOW_TIMEOUT ?= 1800
WIDTH ?= 1600
HEIGHT ?= 900
VIDEO_FRAMES ?= 540
VIDEO ?= out/bphysics-1m.mp4
APP = build/bphysics.app/Contents

.PHONY: all run check test test-slow bench audit app bundle snapshot video icon mac-app preview site-media web release-check
.NOTPARALLEL:
all: build/sluice

build/sluice: workspace.blood $(shell find pkg apps vendor -name '*.blood')
	mkdir -p build
	$(BLOOD) build --release sluice.main -o $@

run: all
	./build/sluice $(ARGS)

check:
	$(BLOOD) check
	$(BLOOD) lint pkg apps

test:
	$(BLOOD) test pkg/bphysics/units_tests.blood pkg/bphysics-gpu/contact_tests.blood \
		pkg/bphysics-gpu/transfer_tests.blood pkg/bphysics-gpu/terrain_tests.blood \
		pkg/bphysics-gpu/tile_tests.blood apps/sluice/benchmark_tests.blood --release --skip-tag slow

test-slow:
	$(BLOOD) test apps/sluice/benchmark_tests.blood --release --tag slow --timeout $(SLOW_TIMEOUT) --show-output

bench: all
	./build/sluice --benchmark --frames $(TICKS) --width $(WIDTH) --height $(HEIGHT) $(ARGS)

audit: all
	./build/sluice --diagnose --frames $(TICKS) $(ARGS)
	./build/sluice --diagnose --frames $(TICKS) $(ARGS) --one-way
	./build/sluice --diagnose --frames $(TICKS) $(ARGS) --gate 0

mac-app: app

app: all
	mkdir -p $(APP)/MacOS $(APP)/Resources
	cp apps/sluice/macos/Info.plist $(APP)/Info.plist
	cp apps/sluice/macos/AppIcon.icns $(APP)/Resources/AppIcon.icns
	cp apps/sluice/assets/OFL.txt $(APP)/Resources/Inter-OFL.txt
	cp vendor/bcompute/vendor/LICENSE $(APP)/Resources/bgpu-LICENSE
	cp vendor/bcompute/vendor/THIRD-PARTY-NOTICES.md $(APP)/Resources/bgpu-NOTICES.md
	cp vendor/bbox3d/LICENSE $(APP)/Resources/bbox3d-LICENSE
	cp vendor/bbox3d/THIRD-PARTY-NOTICES.md $(APP)/Resources/bbox3d-NOTICES.md
	cp build/sluice $(APP)/MacOS/bphysics
	codesign --force --sign - --timestamp=none build/bphysics.app
	codesign --verify --strict build/bphysics.app

bundle: app
	mkdir -p out
	ditto -c -k --keepParent build/bphysics.app out/bphysics-macos-arm64.zip

snapshot: all
	mkdir -p out
	./build/sluice --frames 205 --snapshot out/sluice.ppm --width $(WIDTH) --height $(HEIGHT) $(ARGS)

preview: video

site-media: all
	bash tools/site-media.sh

# The live page. Needs wasm-ld, or its path in BLOOD_WASM_LD.
web:
	$(BLOOD) build --opt z --target wasm32-unknown-unknown --emit cdylib sluice_web.run -o site/live/sluice.wasm
	for f in vendor/bcompute/vendor/LICENSE vendor/bcompute/vendor/THIRD-PARTY-NOTICES.md vendor/bbox3d/LICENSE vendor/bbox3d/THIRD-PARTY-NOTICES.md \
		apps/sluice/assets/OFL.txt; do printf '%s\n\n' "== $$f"; cat "$$f"; echo; done > site/live/notices.txt

video: WIDTH = 1920
video: HEIGHT = 1080
video: all
	mkdir -p out
	set -o pipefail && ./build/sluice --stream --tour --frames $(VIDEO_FRAMES) --width $(WIDTH) --height $(HEIGHT) $(ARGS) | ffmpeg -n -loglevel error \
		-f rawvideo -pixel_format rgba -video_size $(WIDTH)x$(HEIGHT) -framerate 30 -i - \
		-an -c:v libx264 -crf 16 -preset fast -threads 5 -pix_fmt yuv420p -movflags +faststart "$(VIDEO)"

icon:
	sh tools/icon.sh

# Run before tagging: make release-check TAG=v0.1.0
release-check:
	@set -e; v="$(TAG)"; v="$${v#v}"; test -n "$$v" || { echo "usage: make release-check TAG=v0.1.0"; exit 1; }; \
	for f in pkg/*/package.blood; do grep -qF "version: \"$$v\"" $$f || { echo "$$f: version is not $$v"; exit 1; }; done; \
	grep -qF "## [$$v]" CHANGELOG.md || { echo "CHANGELOG.md: no section [$$v]"; exit 1; }
