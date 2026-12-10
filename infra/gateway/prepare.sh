#!/usr/bin/env bash
# Install the bonus fixture under the same state directory as the GPU suites.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=${EVAL_STATE:-"$here/../../.eval-state"}/gateway
uv=${1:?Pass the path to the prepared uv binary}
mkdir -p "$root"
root=$(cd "$root" && pwd)
exec 9>"$root/.prepare.lock"
flock 9

pg_version=16.16
pg="$root/postgresql-$pg_version"
if [[ ! -f $pg/.installed ]]; then
  build=$(mktemp -d "$root/build.XXXXXX")
  trap 'rm -rf "$build"' EXIT
  archive="postgresql-$pg_version.tar.gz"
  curl -fsSL --retry 3 "https://ftp.postgresql.org/pub/source/v$pg_version/$archive" -o "$build/$archive"
  (cd "$build" && printf '%s  %s\n' 3e930f3366f675ab26e873d16201201f8e9b6d9bc13686e4465380271145ea2d "$archive" | sha256sum -c -)
  tar -xzf "$build/$archive" -C "$build"
  (
    cd "$build/postgresql-$pg_version"
    ./configure --prefix="$pg" --without-readline --without-zlib --without-icu
    make -s -j4
    make -s install
  )
  touch "$pg/.installed"
  echo "Installed PostgreSQL $pg_version"
fi
if [[ $(readlink "$root/postgres" || true) != "$pg" ]]; then
  ln -sfn "$pg" "$root/postgres"
  echo "Selected PostgreSQL $pg_version"
fi

venv="$root/venv"
if [[ ! -x $venv/bin/python ]]; then
  "$uv" venv --python 3.12.3 --managed-python "$venv"
fi
export PATH="$venv/bin:$PATH" VIRTUAL_ENV="$venv"
"$uv" pip sync --python "$venv/bin/python" "$here/requirements.lock"
schema=$(python -c 'from importlib.util import find_spec; from pathlib import Path; print(Path(find_spec("litellm").origin).parent / "proxy/schema.prisma")')
stamp=$(sha256sum "$schema" "$here/requirements.lock")
if [[ ! -f $root/prisma.stamp || $(cat "$root/prisma.stamp") != "$stamp" ]] || ! python -c 'from prisma import Prisma' 2>/dev/null; then
  prisma generate --schema "$schema"
  python -c 'from prisma import Prisma'
  printf '%s\n' "$stamp" >"$root/prisma.stamp"
  echo "Generated Prisma client"
fi
