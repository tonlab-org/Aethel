# =============================================================================
# Makefile for Project Aethel LibreOffice Extension (.oxt)
# Automatically bundles extension/ into a distributable Aethel.oxt package
# =============================================================================

PYTHON ?= python
OXT_NAME = Aethel.oxt
DIST_DIR = dist
EXT_DIR = extension

.PHONY: all build oxt clean install check

all: build

build: oxt

oxt:
	@$(PYTHON) build_oxt.py

clean:
	@$(PYTHON) -c "import shutil, os, glob; [shutil.rmtree(p, ignore_errors=True) for p in ['$(DIST_DIR)']]; [os.remove(f) for f in glob.glob('*.oxt')]"
	@echo "Cleaned build artifacts."

check:
	@$(PYTHON) -c "import zipfile; z = zipfile.ZipFile('dist/$(OXT_NAME)'); print('Valid OXT. Contained files:', len(z.namelist())); z.close()"
