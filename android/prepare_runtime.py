"""Configure the pinned python-for-android runtime before its native build."""
from pathlib import Path
import sys


def replace_once(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected python-for-android source in {path}")
    path.write_text(source.replace(old, new))


root = Path(sys.argv[1]) / "pythonforandroid"
recipe = root / "recipes/python3/__init__.py"
replace_once(recipe, "shprint(sh.zip, '-X', stdlib_zip",
             "shprint(sh.zip, '-0', '-X', stdlib_zip")

# Android resolves extension symbols via their declared native dependencies.
# Stock CPython modules can otherwise rely on global interpreter symbols.
replace_once(recipe, "        return join(dirn, 'site-packages')", """
        from pathlib import Path
        from subprocess import check_output, run
        python_library = python_lib_name + '.so'
        for extension in Path(dirn).rglob('*.so'):
            needed = check_output(['patchelf', '--print-needed', extension],
                                  text=True).splitlines()
            if python_library not in needed:
                run(['patchelf', '--page-size', '16384', '--add-needed',
                     python_library, extension], check=True)
        return join(dirn, 'site-packages')""")
