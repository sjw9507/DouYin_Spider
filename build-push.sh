#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"

REGISTRY="${REGISTRY:-registry.cn-shanghai.aliyuncs.com}"
NAMESPACE="${NAMESPACE:-yanfang}"
IMAGE="${IMAGE:-spider-douyin}"
TAG="${TAG:-1.0.1}"

FULL_IMAGE="$REGISTRY/$NAMESPACE/$IMAGE:$TAG"

echo ">>> Building $IMAGE:$TAG ..."
docker build --provenance=false --sbom=false -t "$IMAGE:$TAG" .

echo ">>> Tagging -> $FULL_IMAGE"
docker tag "$IMAGE:$TAG" "$FULL_IMAGE"

echo ">>> Pushing $FULL_IMAGE ..."
docker push "$FULL_IMAGE"

echo ">>> Done: $FULL_IMAGE"

if [[ -t 0 ]]; then
    read -r -n 1 -s -p "按任意键退出..." || true
    echo
fi
