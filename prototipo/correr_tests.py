"""Corre los tests de una carpeta por módulos, varios a la vez.

  python3 prototipo/correr_tests.py [carpeta] [--a-la-vez N]

Cada `test_*.py` va en su propio proceso. Sale en 1 si uno falla o no corre todos sus tests.
Sin `TMPDIR`, los temporales van a `~/.cache/gvmg-tmp`: la cuota de `/tmp` la llenan otras sesiones y ffmpeg aborta.
"""
import argparse
import os
import re
import signal
import subprocess
import sys
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Los más lentos primero (134, 82, 74, 59 y 51 s el 2026-12-26, con la máquina cargada): si uno empieza el último, todos lo esperan.
SLOW = ("test_prueba2", "test_prueba", "test_montaje_voz", "test_plan", "test_tomas")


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


class Children:
    """Los procesos en marcha, para que al cortar la suite no siga ninguno ni arranque otro."""

    def __init__(self):
        self.lock, self.live, self.stopped = threading.Lock(), set(), False

    def start(self, command, env):
        with self.lock:
            if self.stopped:
                raise InterruptedError("la suite se ha cortado")
            child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     errors="replace", env=env)
            self.live.add(child)
            return child

    def stop(self):
        with self.lock:
            self.stopped = True
            for child in self.live:
                child.terminate()


def expected_tests(folder, name):
    return unittest.TestLoader().discover(str(folder), pattern=f"{name}.py").countTestCases()


def run(folder, name, env, children):
    start = time.monotonic()
    child = children.start([sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-p", f"{name}.py"], env)
    out, err = child.communicate()
    # unittest escribe su resumen en stderr; en stdout solo está lo que imprimen los tests.
    ran = re.findall(r"^Ran (\d+) tests? in", err, re.M)
    skipped = re.findall(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", err, re.M)
    return {"name": name, "code": child.returncode, "text": out + err, "seconds": time.monotonic() - start,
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
    expected = {name: expected_tests(args.carpeta, name) for name in names}
    env, results, children = environment(), [], Children()
    with ThreadPoolExecutor(max(1, args.a_la_vez)) as pool:
        try:
            for future in as_completed([pool.submit(run, args.carpeta, name, env, children) for name in names]):
                result = future.result()
                result["bad"] = result["code"] != 0 or not result["ran"] or result["ran"] != expected[result["name"]]
                results.append(result)
                print(f"{'FALLA' if result['bad'] else 'ok   '} {result['name']}: {result['ran']} de "
                      f"{expected[result['name']]} tests, {result['skipped']} saltados, {result['seconds']:.0f} s", flush=True)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            children.stop()
            raise
    failed = [result for result in results if result["bad"]]
    for result in failed:
        print(f"\n===== {result['name']} (código {result['code']}, {result['ran']} de {expected[result['name']]} tests)\n"
              f"{result['text']}")
    print(f"{sum(result['ran'] for result in results)} de {sum(expected.values())} tests, "
          f"{sum(result['skipped'] for result in results)} saltados")
    if failed:
        print("fallan: " + ", ".join(result["name"] for result in failed))
    return 1 if failed else 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    sys.exit(main())
