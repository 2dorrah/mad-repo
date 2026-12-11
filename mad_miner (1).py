#!/usr/bin/env python3
"""MAD MINER — single-file Termux ARM64 builder / RandomX self-test.

This standalone Python file builds a distinct native `mad-miner` executable
against upstream RandomX. It is currently a local RandomX self-test scaffold,
NOT a pool miner: Stratum jobs/shares and Nano payout have not been implemented.

Termux prerequisites: pkg install python clang cmake make git
Usage: python mad_miner.py [--build | --self-test | --install | --clean]
"""
from __future__ import annotations
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

APP = "MAD MINER"
VERSION = "0.2.0"
RANDOMX_TAG = "v1.2.1"
ROOT = Path.home() / ".mad-miner-build"
SRC = ROOT / "src"
BUILD = ROOT / "build"
BINARY = BUILD / "mad-miner"

CPP = r'''#include <randomx.h>
#include <array>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
struct CacheFree { void operator()(randomx_cache* p) const { if (p) randomx_release_cache(p); } };
struct VmFree { void operator()(randomx_vm* p) const { if (p) randomx_destroy_vm(p); } };
int main(int argc, char** argv) {
  if (argc > 1 && std::string(argv[1]) == "--help") {
    std::cout << "MAD MINER 0.2.0 (ARM64 native RandomX test)\\n"
                 "Usage: mad-miner [--self-test|--help]\\n"
                 "This build does not connect to a pool or submit shares.\\n";
    return 0;
  }
  const std::string key = "MAD-MINER-RANDOMX-SELF-TEST";
  const std::string input = "MAD MINER ARM64 Termux self-test";
  std::cout << "[MAD] Initializing RandomX light cache...\\n" << std::flush;
  std::unique_ptr<randomx_cache, CacheFree> cache(randomx_alloc_cache(RANDOMX_FLAG_DEFAULT));
  if (!cache) { std::cerr << "[MAD] ERROR: RandomX cache allocation failed.\\n"; return 2; }
  randomx_init_cache(cache.get(), key.data(), key.size());
  std::unique_ptr<randomx_vm, VmFree> vm(randomx_create_vm(RANDOMX_FLAG_DEFAULT, cache.get(), nullptr));
  if (!vm) { std::cerr << "[MAD] ERROR: RandomX VM creation failed.\\n"; return 2; }
  std::array<unsigned char, RANDOMX_HASH_SIZE> hash{};
  randomx_calculate_hash(vm.get(), input.data(), input.size(), hash.data());
  std::ostringstream out; out << std::hex << std::setfill('0');
  for (auto b : hash) out << std::setw(2) << static_cast<unsigned>(b);
  std::cout << "[MAD] RandomX self-test passed.\\n[MAD] Hash: " << out.str() << "\\n"
               "[MAD] Local test only; no pool connection, shares, or payouts.\\n";
  return 0;
}
'''

CMAKE = f'''cmake_minimum_required(VERSION 3.20)
project(mad_miner LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
include(FetchContent)
set(BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(ARCH native CACHE STRING "RandomX architecture")
FetchContent_Declare(randomx GIT_REPOSITORY https://github.com/tevador/RandomX.git GIT_TAG {RANDOMX_TAG} GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(randomx)
add_executable(mad-miner main.cpp)
target_include_directories(mad-miner PRIVATE ${{randomx_SOURCE_DIR}}/src)
target_link_libraries(mad-miner PRIVATE randomx)
target_compile_options(mad-miner PRIVATE -O2 -Wall -Wextra)
'''

def run(cmd: list[str], *, cwd: Path | None = None) -> None:
    print("[MAD] $", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)

def check_environment() -> None:
    if platform.machine().lower() not in {"aarch64", "arm64"}:
        raise RuntimeError(f"Expected ARM64/AArch64; detected {platform.machine()}.")
    if not os.environ.get("PREFIX") or "com.termux" not in os.environ.get("PREFIX", ""):
        print("[MAD] Warning: Termux was not detected; continuing if build tools exist.")
    missing = [x for x in ("cmake", "clang", "git", "make") if shutil.which(x) is None]
    if missing:
        raise RuntimeError("Missing build tools: " + ", ".join(missing) +
                           ". In Termux run: pkg update && pkg install python clang cmake make git")

def build() -> None:
    check_environment()
    ROOT.mkdir(parents=True, exist_ok=True)
    SRC.mkdir(parents=True, exist_ok=True)
    (SRC / "main.cpp").write_text(CPP, encoding="utf-8")
    (ROOT / "CMakeLists.txt").write_text(CMAKE, encoding="utf-8")
    run(["cmake", "-S", str(ROOT), "-B", str(BUILD), "-DCMAKE_BUILD_TYPE=Release", "-DARCH=native"])
    run(["cmake", "--build", str(BUILD), "--parallel", str(max(1, os.cpu_count() or 1))])
    if not BINARY.is_file():
        raise RuntimeError("Build completed but expected binary was not found: " + str(BINARY))
    print(f"\\n[MAD] Build complete: {BINARY}")
    run([str(BINARY), "--self-test"])

def self_test() -> None:
    if not BINARY.is_file():
        raise RuntimeError("Native binary not built yet. Run: python mad_miner.py --build")
    run([str(BINARY), "--self-test"])

def install() -> None:
    if not BINARY.is_file():
        raise RuntimeError("Build first: python mad_miner.py --build")
    prefix = os.environ.get("PREFIX")
    if not prefix:
        raise RuntimeError("Termux PREFIX is not set. Run this inside Termux.")
    target = Path(prefix) / "bin" / "mad-miner"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(BINARY, target)
    target.chmod(0o755)
    print(f"[MAD] Installed: {target}")

def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP} {VERSION} — Termux ARM64 single-file builder")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--build", action="store_true", help="Build native RandomX self-test executable")
    action.add_argument("--self-test", action="store_true", help="Run the already-built local RandomX test")
    action.add_argument("--install", action="store_true", help="Install built executable into Termux $PREFIX/bin")
    action.add_argument("--clean", action="store_true", help="Remove generated build directory")
    args = parser.parse_args()
    try:
        print(f"{APP} {VERSION} | Android Termux / ARM64")
        if args.clean:
            shutil.rmtree(ROOT, ignore_errors=True)
            print("[MAD] Build files removed.")
        elif args.self_test:
            self_test()
        elif args.install:
            install()
        else:
            build()
        return 0
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"[MAD] ERROR: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
