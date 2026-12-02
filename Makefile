SOURCES=$(shell python3 scripts/read-config.py --sources )
FAMILY=$(shell python3 scripts/read-config.py --family )

help:
	@echo "###"
	@echo "# Build targets for $(FAMILY)"
	@echo "###"
	@echo
	@echo "  make build:  Builds the fonts and places them in the fonts/ directory"
	@echo "  make test:   Tests the fonts with fontbakery (Google Fonts profile)"
	@echo

build: build.stamp

venv: venv/touchfile

venv/touchfile: requirements.txt
	test -d venv || python3 -m venv venv
	. venv/bin/activate; pip install -Ur requirements.txt
	touch venv/touchfile

build.stamp: venv sources/config.yaml $(SOURCES)
	. venv/bin/activate; gftools builder sources/config.yaml
	touch build.stamp

test: venv build.stamp
	. venv/bin/activate; pip install -q "fontbakery[googlefonts]" shaperglot; mkdir -p out/fontbakery; fontbakery check-googlefonts -l WARN --full-lists --succinct --html out/fontbakery/fontbakery-report.html $(shell find fonts/ttf -type f -name "*.ttf") || echo '::warning file=sources/config.yaml,title=fontbakery failures::The fontbakery QA check reported errors in your font. Please check the generated report.'

clean:
	rm -rf venv build.stamp out
	find . -name "*.pyc" -delete
