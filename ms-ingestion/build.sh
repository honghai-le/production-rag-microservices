#!/usr/bin/env bash
# Assembles build/ for `sam deploy`: dependencies for Lambda (arm64), the code, and the gRPC client code
# generated from ../protos. Every function of this service uses the same package.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf build generated
mkdir -p build generated
python -m grpc_tools.protoc -I ../protos --python_out=generated --grpc_python_out=generated --pyi_out=generated \
  ../protos/rag/guardrail/v1/guardrail.proto
pip install -r requirements.txt -t build \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.13 --only-binary=:all:
cp -r handler.py api_handler.py src build/
cp -r generated/rag build/
