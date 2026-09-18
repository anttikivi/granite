# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

.POSIX:
.SUFFIXES:

NPX = npx
PYTHON = python3
UVX = uvx

AUTOPEP8_PACKAGE = autopep8
AUTOPEP8 = autopep8
RUFF_PACKAGE = ruff
RUFF = ruff
PRETTIER = prettier
REUSE_PACKAGE = reuse[charset-normalizer]
REUSE = reuse

AUTOPEP8_VERSION = 2.3.2
RUFF_VERSION = 0.16.8
PRETTIER_VERSION = 3.9.6
REUSE_VERSION = 6.2.0

AUTOPEP8_FILES = build.py
RUFF_FILES = build.py
PRETTIER_FILES = "*.md" "*.json"
REUSE_FILES = build.py Makefile

AUTOPEP8_OPTIONS = --aggressive --aggressive
PRETTIER_OPTIONS = --tab-width 4

all: build

lint: FORCE
	@if command -v "$(NPX)" >/dev/null 2>&1; then \
		"$(NPX)" -- $(PRETTIER)@$(PRETTIER_VERSION) $(PRETTIER_FILES) \
			--check \
			$(PRETTIER_OPTIONS); \
	else \
		printf 'command "%s" not found\n' "$(NPX)" >&2; \
	fi
	@if command -v "$(UVX)" >/dev/null 2>&1; then \
		"$(UVX)" --from='$(AUTOPEP8_PACKAGE)@$(AUTOPEP8_VERSION)' \
			"$(AUTOPEP8)" --diff --exit-code $(AUTOPEP8_OPTIONS) \
			$(AUTOPEP8_FILES); \
		status=$$?; \
		if [ "$${status}" -ne 0 ]; then \
			printf "checking Python files' formatting failed\n"; \
			exit 1; \
		fi; \
		"$(UVX)" --from='$(RUFF_PACKAGE)@$(RUFF_VERSION)' "$(RUFF)" check \
			$(RUFF_FILES); \
		status=$$?; \
		if [ "$${status}" -ne 0 ]; then \
			printf 'linting Python files failed\n'; \
			exit 1; \
		fi; \
		"$(UVX)" --from='$(REUSE_PACKAGE)@$(REUSE_VERSION)' "$(REUSE)" lint; \
	else \
		printf 'command "%s" not found\n' "$(UVX)" >&2; \
	fi

format: FORCE
	@if command -v "$(NPX)" >/dev/null 2>&1; then \
		"$(NPX)" -- $(PRETTIER)@$(PRETTIER_VERSION) $(PRETTIER_FILES) \
			--write \
			$(PRETTIER_OPTIONS); \
	else \
		printf 'command "%s" not found\n' "$(NPX)" >&2; \
	fi
	@if command -v "$(UVX)" >/dev/null 2>&1; then \
		"$(UVX)" --from='$(AUTOPEP8_PACKAGE)@$(AUTOPEP8_VERSION)' \
			"$(AUTOPEP8)" --in-place $(AUTOPEP8_OPTIONS) $(AUTOPEP8_FILES); \
		"$(UVX)" --from='$(REUSE_PACKAGE)@$(REUSE_VERSION)' \
			"$(REUSE)" annotate \
			-c "Antti Kivi <antti@anttikivi.com>" \
			-l GPL-3.0-or-later \
			-y 2026 \
			--copyright-prefix spdx-symbol \
			$(REUSE_FILES); \
	else \
		printf 'command "%s" not found\n' "$(UVX)" >&2; \
	fi

build: FORCE
	$(PYTHON) build.py

FORCE: ;
