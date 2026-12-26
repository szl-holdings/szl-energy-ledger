#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# SZL static Space runtime identity (szl.build-info/v1).
# Runs from /docker-entrypoint.d before nginx starts. The revision is OBSERVED
# only from the Space environment (SZL_GIT_SHA or A11OY_GIT_SHA) and only when
# it is an immutable 40-hex commit that is not all zeros. Otherwise no file is
# written and nginx answers /api/build-info with 503 UNAVAILABLE (fail closed).
set -u
out=/usr/share/nginx/html/api/build-info
mkdir -p /usr/share/nginx/html/api
rm -f "$out"
rev=""
src="UNAVAILABLE"
for key in SZL_GIT_SHA A11OY_GIT_SHA; do
  eval "val=\${$key:-}"
  val=$(printf '%s' "$val" | tr 'A-F' 'a-f' | tr -d '[:space:]')
  case "$val" in
    *[!0-9a-f]*|"") continue ;;
  esac
  if [ "${#val}" -eq 40 ] && [ "$val" != "0000000000000000000000000000000000000000" ]; then
    rev="$val"; src="env:$key"; break
  fi
done
[ -n "$rev" ] || exit 0
svc="${SZL_SERVICE_NAME:-unknown}"
sid="${SPACE_ID:-}"
printf '{"schema":"szl.build-info/v1","status":"OBSERVED","service":"%s","space_id":"%s","build":{"state":"OBSERVED","revision":"%s","revision_source":"%s","version":null,"version_source":"UNKNOWN","working_tree":"UNKNOWN","working_tree_source":"UNKNOWN","field_evidence":{"revision":"OBSERVED","version":"UNKNOWN","working_tree":"UNKNOWN"}},"runtime":{"server":"nginx","platform":"linux"},"receipt_minted":false}\n' "$svc" "$sid" "$rev" "$src" > "$out"
