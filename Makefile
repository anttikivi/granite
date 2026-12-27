# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

.POSIX:
.SUFFIXES:

NPX = npx
PYTHON = python3
UVX = uvx

BASEDPYRIGHT = basedpyright
RUFF_PACKAGE = ruff
RUFF = ruff
PRETTIER = prettier
REUSE_PACKAGE = reuse[charset-normalizer]
REUSE = reuse
STYLUA_PACKAGE = git+https://github.com/JohnnyMorganz/StyLua
STYLUA = stylua

BASEDPYRIGHT_VERSION = 1.40.2
RUFF_VERSION = 0.17.8
PRETTIER_VERSION = 3.10.3
REUSE_VERSION = 6.3.0
STYLUA_VERSION = 2.7.0

RUFF_FILES = build.py
PRETTIER_FILES = "*.md" "*.json" "neovim/*.md"
STYLUA_FILES = neovim neovim-test.lua
REUSE_FILES = build.py Makefile terminal-profile.swift \
	neovim/colors/granite.lua neovim/lua/granite/init.lua \
	neovim-test.lua publish-neovim.sh .github/workflows/neovim.yml

all: build

lint: FORCE
	@if command -v "$(NPX)" >/dev/null 2>&1; then \
		"$(NPX)" -- $(PRETTIER)@$(PRETTIER_VERSION) $(PRETTIER_FILES) --check; \
	else \
		printf 'command "%s" not found\n' "$(NPX)" >&2; \
	fi
	@if command -v "$(UVX)" >/dev/null 2>&1; then \
		"$(UVX)" --from='$(RUFF_PACKAGE)@$(RUFF_VERSION)' "$(RUFF)" format \
			--check --diff $(RUFF_FILES); \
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
		"$(UVX)" "$(BASEDPYRIGHT)@$(BASEDPYRIGHT_VERSION)"; \
		status=$$?; \
		if [ "$${status}" -ne 0 ]; then \
			printf 'type checking Python files failed\n'; \
			exit 1; \
		fi; \
		"$(UVX)" --from='$(STYLUA_PACKAGE)@v$(STYLUA_VERSION)' "$(STYLUA)" \
			--check $(STYLUA_FILES); \
		status=$$?; \
		if [ "$${status}" -ne 0 ]; then \
			printf "checking Lua files' formatting failed\n"; \
			exit 1; \
		fi; \
		"$(UVX)" --from='$(REUSE_PACKAGE)@$(REUSE_VERSION)' "$(REUSE)" lint; \
	else \
		printf 'command "%s" not found\n' "$(UVX)" >&2; \
	fi

format: FORCE
	@if command -v "$(NPX)" >/dev/null 2>&1; then \
		"$(NPX)" -- $(PRETTIER)@$(PRETTIER_VERSION) $(PRETTIER_FILES) --write; \
	else \
		printf 'command "%s" not found\n' "$(NPX)" >&2; \
	fi
	@if command -v "$(UVX)" >/dev/null 2>&1; then \
		"$(UVX)" --from='$(RUFF_PACKAGE)@$(RUFF_VERSION)' "$(RUFF)" format \
			$(RUFF_FILES); \
		"$(UVX)" --from='$(STYLUA_PACKAGE)@v$(STYLUA_VERSION)' "$(STYLUA)" \
			$(STYLUA_FILES); \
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
