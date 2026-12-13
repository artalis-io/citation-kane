#!/bin/sh
# Format handwritten C and C headers with clang-format 22.1.8 (.clang-format).
# The version is pinned: other releases format some constructs differently.
# CI installs it with `pipx install clang-format==22.1.8`; Homebrew LLVM 22.1.8
# has it too. Adapted from Xlm Rose tools/format.sh (see PROVENANCE.md).
#   tools/format.sh           rewrite in place
#   tools/format.sh --check   fail on any difference (make lint, CI)
# The generated table (src/scan/abbrev_builtin.h) is not formatted.
set -eu
cd "$(dirname "$0")/.."
fmt=${CLANG_FORMAT:-clang-format}
"$fmt" --version | grep -q 'version 22\.1\.8' || { echo "clang-format 22.1.8 is required (CLANG_FORMAT=$fmt)" >&2; exit 1; }
if [ "${1:-}" = --check ]; then
    set -- --dry-run --Werror
else
    set -- -i
fi
find src include cli test fuzz formal -type f \( -name '*.c' -o -name '*.h' \) \
    ! -name abbrev_builtin.h -print 2>/dev/null | LC_ALL=C sort | xargs "$fmt" "$@"
