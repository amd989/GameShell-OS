REVISION=1
build() { make $CROSS CC="$T-gcc $CPU" PKG_CONFIG=$T-pkg-config WITH_NETWORK=false; }
install_to() { alone opentyrian; }
