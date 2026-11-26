#!/bin/bash
set -euo pipefail

echo; echo "==== packages-runtime.sh ===="

export DEBIAN_FRONTEND=noninteractive

apt-get update

# Python, Hugo and the other tools come from the base image and
# requirements.txt; see the Dockerfile.
apt-get install -y                              \
    git                                         \

