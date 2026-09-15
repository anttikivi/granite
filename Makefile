# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

.POSIX:
.SUFFIXES:

UVX = uvx

lint: FORCE
	if command -v "$(UVX)" >/dev/null 2>&1; then \
		uvx --from='reuse[charset-normalizer]' reuse lint; \
	else \
		printf 'command "%s" not found\n' "$(UVX)" >&2; \
	fi

format: FORCE
	if command -v "$(UVX)" >/dev/null 2>&1; then \
		uvx --from='reuse[charset-normalizer]' reuse annotate \
			-c "Antti Kivi <antti@anttikivi.com>" \
			-l GPL-3.0-or-later \
			-y 2026 \
			--copyright-prefix spdx-symbol \
			Makefile; \
	else \
		printf 'command "%s" not found\n' "$(UVX)" >&2; \
	fi

FORCE: ;
