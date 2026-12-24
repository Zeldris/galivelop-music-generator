"""Corre los tests de una carpeta por módulos, varios a la vez.

  python3 prototipo/correr_tests.py [carpeta] [--a-la-vez N]

Cada `test_*.py` va en su propio proceso. Sale en 1 si uno falla o si entre todos corren menos tests de los que hay.
Sin `TMPDIR`, los temporales van a `~/.cache/gvmg-tmp`: la cuota de `/tmp` la llenan otras sesiones y ffmpeg aborta.
"""
import argparse
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Los más lentos primero (62, 44, 41 y 27 s el 2026-12-24): si uno empieza el último, todos lo esperan.
SLOW = ("test_prueba", "test_tomas", "test_prueba2", "test_plan")


def modules(folder):
    names = sorted(path.stem for path in folder.glob("test_*.py"))
    return sorted(names, key=lambda name: SLOW.index(name) if name in SLOW else len(SLOW))


def environment(home=None):
    env = dict(os.environ)
    if not env.get("TMPDIR"):
        folder = Path(home or Path.home()) / ".cache/gvmg-tmp"
        folder.mkdir(parents=True, exist_ok=True)
        env["TMPDIR"] = str(folder)
    return env


def run(folder, name, env):
    start = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-p", f"{name}.py"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env)
    ran = re.findall(r"^Ran (\d+) tests? in", done.stdout, re.M)
    skipped = re.findall(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", done.stdout, re.M)
    return {"name": name, "code": done.returncode, "text": done.stdout, "seconds": time.monotonic() - start,
            "ran": int(ran[-1]) if ran else 0, "skipped": int(skipped[-1]) if skipped else 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("carpeta", nargs="?", type=Path, default=HERE)
    parser.add_argument("--a-la-vez", type=int, default=3)
    args = parser.parse_args(argv)
    names = modules(args.carpeta)
    if not names:
        print(f"no hay ningún test_*.py en {args.carpeta}")
        return 1
    expected = unittest.TestLoader().discover(str(args.carpeta)).countTestCases()
    env, results = environment(), []
    with ThreadPoolExecutor(max(1, args.a_la_vez)) as pool:
        for future in as_completed([pool.submit(run, args.carpeta, name, env) for name in names]):
            result = future.result()
            results.append(result)
            print(f"{'ok   ' if result['code'] == 0 else 'FALLA'} {result['name']}: {result['ran']} tests, "
                  f"{result['skipped']} saltados, {result['seconds']:.0f} s", flush=True)
    failed = [result for result in results if result["code"]]
    for result in failed:
        print(f"\n===== {result['name']} (código {result['code']})\n{result['text']}")
    ran = sum(result["ran"] for result in results)
    print(f"{ran} de {expected} tests, {sum(result['skipped'] for result in results)} saltados")
    if failed:
        print("fallan: " + ", ".join(result["name"] for result in failed))
        return 1
    if ran < expected:
        print(f"faltan {expected - ran} tests por correr")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
