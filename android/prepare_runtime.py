"""Configure the pinned python-for-android runtime before its native build."""
from pathlib import Path
import sys


def replace_once(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise RuntimeError(f"Unexpected python-for-android source in {path}")
    path.write_text(source.replace(old, new))


root = Path(sys.argv[1]) / "pythonforandroid"
bootstrap = root / "bootstraps/common/build/jni/application/src/start.c"
# The bootstrap has already changed into ANDROID_UNPACK. Wide literals avoid
# formatting a narrow Android path into the interpreter's wide path list.
start = bootstrap.read_text()
begin = start.index("wchar_t wchar_zip_path")
end = start.index("#else", begin)
replace_once(bootstrap, start[begin:end], """
            config.module_search_paths_set = 1;
            if (PyStatus_Exception(PyWideStringList_Append(
                    &config.module_search_paths, L"./_python_bundle/stdlib.zip")) ||
                PyStatus_Exception(PyWideStringList_Append(
                    &config.module_search_paths, L"./_python_bundle/modules"))) {
                LOGP("Unable to configure Python module paths");
                return 1;
            }
        """)

recipe = root / "recipes/python3/__init__.py"
replace_once(recipe, "shprint(sh.zip, '-X', stdlib_zip",
             "shprint(sh.zip, '-0', '-X', stdlib_zip")
