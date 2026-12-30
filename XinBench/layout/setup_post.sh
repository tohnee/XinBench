#!/bin/sh
# Rebuild the private local post-layout dependencies used on ARM64 macOS.
# Requires an existing Tcl 8.6, uv, a C compiler, and ngspice 47 in PATH.
set -eu
cd "$(dirname "$0")"
root=$PWD
tcl_prefix=${TCL_PREFIX:-/opt/homebrew/opt/tcl-tk}
mkdir -p "$root/.tool/models_nom"
UV_CACHE_DIR="$root/.tool/uvcache" uv pip install --python "$root/../../dram-bench/.venv/bin/python" --target "$root/.tool/lib" zstandard==0.25.0 tomli-w==1.2.0 PyYAML==6.0.5
cd "$root/.tool"
fetch_checked() {
  url=$1
  path=$2
  sha=$3
  if [ ! -f "$path" ]; then
    curl --fail --location --silent --show-error --retry 3 "$url" -o "$path.part"
    echo "$sha  $path.part" | shasum -a 256 -c -
    mv "$path.part" "$path"
  fi
  echo "$sha  $path" | shasum -a 256 -c -
}
fetch_checked 'https://raw.githubusercontent.com/rjordans/freepdk45-open-pdks/784b1a483a5f4de362d6f3629378de1199453f3c/freepdk45/libs.tech/magic/freepdk45.tech' freepdk45.tech f6d8f7936f449cec8d19068881cccf1f79773a07dad2abee4dcb68c33b3a538e
base='https://raw.githubusercontent.com/VLSIDA/OpenRAM/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models/models_nom'
fetch_checked "$base/NMOS_VTG.inc" models_nom/NMOS_VTG.inc 62b301162a0889e52fd0ce590b9e5b6393a507c96b7a4825e4721143bd9a8197
fetch_checked "$base/NMOS_VTL.inc" models_nom/NMOS_VTL.inc 1c80d86657f3b37c6c5465691b5de68883ad08797ccd2dc25c591ff1d0682426
fetch_checked "$base/PMOS_VTG.inc" models_nom/PMOS_VTG.inc c72fa9eff863aa40260e68c3226324e24ee9bbb4825c9ccfd63ee2c76aae44b1
fetch_checked "$base/PMOS_VTL.inc" models_nom/PMOS_VTL.inc 9b5d6a5ffda16b8fb06f2a0b2824db8c8e1731275509e3bccedbe80994b1a430
fetch_checked 'https://codeload.github.com/RTimothyEdwards/magic/tar.gz/refs/tags/8.3.701' magic.tar.gz a6d6f6af0c85f5bbf2ba86f6fc1db2aaefd538fec9995fbbb9ba8f2b99dbf12c
if [ ! -x "$root/.tool/magic/bin/magic" ]; then
  tar xzf magic.tar.gz
  cd magic-8.3.701
  export CFLAGS='-O2 -Wno-error=implicit-function-declaration -Wno-error=incompatible-function-pointer-types'
  ./configure --prefix="$root/.tool/magic" --without-opengl --without-cairo --disable-magic-builddate --without-tk --without-x --with-interpreter=tcl --with-tcl="$tcl_prefix/lib" --with-tclincls="$tcl_prefix/include/tcl-tk" --with-tcllibs="$tcl_prefix/lib" >../magic-config.log 2>&1
  make -j4 >../magic-make.log 2>&1
  make install >../magic-install.log 2>&1
fi
test "$("$root/.tool/magic/bin/magic" --version)" = 8.3.701
ngspice --version
