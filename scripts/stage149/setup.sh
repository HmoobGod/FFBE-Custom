#!/usr/bin/env bash
# Install the tool versions used for the 9096 build on the Debian 13 cloud image.
set -euo pipefail
tools_dir=${FFBE_STAGE149_TOOLS:-/workspace/.ffbe-toolchain/stage149}
mkdir -p "$tools_dir"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

fetch() {
    local url=$1 name=$2 digest=$3
    curl -fsSL --retry 2 "$url" -o "$work/$name"
    (cd "$work" && printf '%s  %s\n' "$digest" "$name" | sha256sum --check --status)
}
fetch 'https://dl.google.com/android/repository/build-tools_r36_linux.zip' sdk.zip 5d9ac77fb6ff43d9da518a337b4fcf8f9097113df531d99ccefe80ef7ce8250b
unzip -oq "$work/sdk.zip" -d "$tools_dir/sdk36"
fetch 'https://dl.google.com/android/repository/platform-33-ext5_r01.zip' platform.zip 3d6189a18d0cebd4e518b8728de0e6b940d95c96b57316769dd56ee2d1708d10
unzip -oq "$work/platform.zip" 'android-33-ext5/android.jar' -d "$tools_dir"
fetch 'https://github.com/pxb1988/dex2jar/releases/download/v2.4/dex-tools-v2.4.zip' dex-tools.zip ee7c45eb3c1d2474a6145d8d447e651a736a22d9664b6d3d3be5a5a817dda23a
unzip -oq "$work/dex-tools.zip" -d "$tools_dir"

mkdir -p "$work/apt/lists/partial" "$work/apt/archives/partial" "$tools_dir/smali"
printf '%s\n' 'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian trixie main' > "$work/sources.list"
options=(-o "Dir::Etc::sourcelist=$work/sources.list" -o Dir::Etc::sourceparts=-
         -o "Dir::State::lists=$work/apt/lists" -o "Dir::Cache::archives=$work/apt/archives"
         -o Debug::NoLocking=true -o Acquire::Retries=2 -o Acquire::Languages=none)
apt-get "${options[@]}" update -qq
# Download explicit runtime dependencies, even if an image already installed a subset.
(cd "$work/apt/archives" && apt-get "${options[@]}" download libsmali-java=2.5.2.git2771eae-4 libantlr3-runtime-java libguava-java libjcommander-java libatinject-jsr330-api-java liberror-prone-java libjsr305-java)
for package in "$work/apt/archives/"*.deb; do
    dpkg-deb -x "$package" "$tools_dir/smali"
done
java -cp "$tools_dir/smali/usr/share/java/*" org.jf.smali.Main --version
"$tools_dir/sdk36/android-16/d8" --version
