#!/usr/bin/env sh
set -eu
PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
CACHE_DIR="$PROJECT_ROOT/.cache/tools"
GENERATOR_JAR="$CACHE_DIR/openapi-generator-cli-7.26.0.jar"
GENERATOR_SHA=1760050094997b9cc790cc1350be095f15da8c08a996b184d3eadc4ccda5e35e
verify_generator() {
  printf '%s  %s\n' "$GENERATOR_SHA" "$1" | sha256sum --check --status
}
download_generator() {
  curl --fail --silent --show-error --location --retry 2 --retry-max-time 45 --max-time 30 \
    "$1/org/openapitools/openapi-generator-cli/7.26.0/openapi-generator-cli-7.26.0.jar" --output "$DOWNLOAD" &&
    verify_generator "$DOWNLOAD"
}
mkdir -p "$CACHE_DIR"
if [ ! -f "$GENERATOR_JAR" ]; then
  DOWNLOAD=$(mktemp "$GENERATOR_JAR.XXXXXX")
  trap 'rm -f "$DOWNLOAD"' EXIT
  download_generator https://repo.maven.apache.org/maven2 ||
    download_generator https://maven-central.storage-download.googleapis.com/maven2
  mv "$DOWNLOAD" "$GENERATOR_JAR"
fi
verify_generator "$GENERATOR_JAR"
exec "${JAVA_HOME:+$JAVA_HOME/bin/}java" -jar "$GENERATOR_JAR" "$@"
