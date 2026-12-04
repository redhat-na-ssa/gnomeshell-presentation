PY := .venv/bin/python

.PHONY: pages renumber setup images html pdf png serve check check-contrast clean

setup:
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	npm install

images:
	$(PY) scripts/build_diagrams.py

html: images
	npm run build:html

pdf: images
	npm run build:pdf

serve:
	npm run serve

clean:
	rm -rf dist images/generated

check:
	$(PY) scripts/check_links.py

png: images
	timeout 120 marp --no-stdin slides/presentation.md --theme slides/theme/dark.css --allow-local-files --images png -o dist/png/s.png

# Colour-blindness check: make check-contrast PAGES="29 30"
PAGES ?= 29 30
check-contrast: png
	$(PY) scripts/check_contrast.py $(PAGES)

renumber:
	$(PY) scripts/renumber_links.py

# Self-contained site for GitHub Pages (Settings -> Pages -> main branch, /docs folder)
pages: images
	rm -rf docs && mkdir -p docs/images/generated
	timeout 120 marp --no-stdin slides/presentation.md --theme slides/theme/dark.css --allow-local-files -o docs/index.html
	cp images/generated/*.svg docs/images/generated/
	sed -i 's#\.\./images/generated/#images/generated/#g' docs/index.html
	touch docs/.nojekyll
