# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

.POSIX:
.SUFFIXES:

NPX = npx
UVX = uvx

PRETTIER = prettier
REUSE_PACKAGE = reuse[charset-normalizer]
REUSE = reuse

PRETTIER_VERSION = 3.9.6
REUSE_VERSION = 6.2.0

PRETTIER_FILES = "*.md" "*.json"
REUSE_FILES = Makefile

PRETTIER_OPTIONS = --tab-width 4

lint: FORCE
	@if command -v "$(NPX)" >/dev/null 2>&1; then \
		"$(NPX)" -- $(PRETTIER)@$(PRETTIER_VERSION) $(PRETTIER_FILES) \
			--check \
			$(PRETTIER_OPTIONS); \
	else \
		printf 'command "%s" not found\n' "$(NPX)" >&2; \
	fi
	@if command -v "$(UVX)" >/dev/null 2>&1; then \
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

FORCE: ;
