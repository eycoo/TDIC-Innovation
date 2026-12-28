"""Build the local planner and keep the existing HomoloGuard review at /homologuard/."""
from pathlib import Path
from shutil import copyfile, copytree, which
from subprocess import run
from sys import executable

WEB = Path(__file__).resolve().parent
APP = WEB / 'heijunka'
BUILD = WEB.parent / 'build'
SITE = BUILD / 'pages'
TARGET = 'wasm32-unknown-unknown'


def publish():
    bindgen = which('wasm-bindgen', path=str(BUILD / 'tools')) or which('wasm-bindgen')
    if not bindgen:
        raise SystemExit('Install wasm-bindgen-cli 0.2.131 or put its binary in build/tools.')
    run(['cargo', 'build', '--locked', '--release', '--target', TARGET,
         '--target-dir', str(APP / 'target')], cwd=APP, check=True)
    run([executable, '-I', str(WEB / 'build.py')], check=True)
    # The legacy builder checks its output allowlist before any files are staged.
    copytree(BUILD / 'site', SITE / 'homologuard', dirs_exist_ok=True)
    for name in ('inter.woff2', 'Inter-LICENSE.txt', 'HEIJUNKA-demo.mp4', 'HomoloGuard-demo.mp4'):
        dest = SITE / 'assets' / name
        dest.parent.mkdir(exist_ok=True)
        copyfile(WEB / 'assets' / name, dest)
    copyfile(APP / 'engine' / 'NUMPY-LICENSE.txt', SITE / 'assets' / 'NUMPY-LICENSE.txt')
    for name in ('index.html', 'start.js', 'worker.js', 'app.css', 'review.css',
                 'brief.css', 'mark.svg', 'evidence.json'):
        copyfile(APP / name, SITE / name)
    for name in ('scenes.js', 'illustrations.js', 'scenes.css', 'line.webp', 'zone.webp', 'gate.webp'):
        dest = SITE / 'scenes' / name
        dest.parent.mkdir(exist_ok=True)
        copyfile(APP / 'scenes' / name, dest)
    run([bindgen, '--target', 'web', '--no-typescript', '--out-dir', str(SITE / 'pkg'),
         str(APP / 'target' / TARGET / 'release' / 'heijunka.wasm')], check=True)
    print(f'Static site ready in {SITE}')


if __name__ == '__main__':
    publish()
