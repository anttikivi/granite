#!/bin/sh

# SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
#
# SPDX-License-Identifier: GPL-3.0-or-later

# Publish the built Neovim plugin from out/neovim to its own Git repository.
#
# usage: publish-neovim.sh <remote> [<tag>]
#
# Without a tag, the build is committed to the main branch of the remote if it
# differs from what is there. With a tag, only the tag is pushed. It points to
# the published commit that has the same files as the build. If there is none,
# the tag gets a commit of its own so that tagging an older version doesn't
# change the main branch.

set -eu

remote=$1
tag=${2:-}

root=$(cd "$(dirname "$0")" && pwd)
source_commit=$(git -C "${root}" rev-parse HEAD)

work_dir=$(mktemp -d)
trap 'rm -rf "${work_dir}"' EXIT

git clone --quiet --no-checkout "${remote}" "${work_dir}"
cd "${work_dir}"

# The remote is empty before the first build is published.
git symbolic-ref HEAD refs/heads/main
if git rev-parse --quiet --verify origin/main >/dev/null; then
	git update-ref HEAD origin/main
fi

# Start from an empty index so that files missing from the build are removed.
git read-tree --empty
cp -R "${root}/out/neovim/." .
git add --all --force .
tree=$(git write-tree)

# The tag may have a commit of its own that isn't in the history of main.
if [ -n "${tag}" ] &&
	[ "$(git rev-parse --quiet --verify "refs/tags/${tag}^{tree}")" = "${tree}" ]; then
	echo "the tag ${tag} is already published"
	exit 0
fi

commit=
if git rev-parse --quiet --verify HEAD >/dev/null; then
	if [ -n "${tag}" ]; then
		commit=$(git log --format='%T %H' |
			awk -v tree="${tree}" '$1 == tree && !found { print $2; found = 1 }')
	elif [ "$(git rev-parse 'HEAD^{tree}')" = "${tree}" ]; then
		echo "the published plugin is already up to date"
		exit 0
	fi
fi

if [ -z "${commit}" ]; then
	bot="github-actions[bot]"
	git -c user.name="${bot}" \
		-c user.email="41898282+${bot}@users.noreply.github.com" \
		commit --quiet -m "Build from anttikivi/granite@${source_commit}"
	commit=$(git rev-parse HEAD)
fi

if [ -n "${tag}" ]; then
	git push origin "${commit}:refs/tags/${tag}"
else
	git push origin "${commit}:refs/heads/main"
fi
