from __future__ import annotations

from pathlib import Path

from Cython.Build import cythonize
from setuptools import Extension, setup


ROOT = Path(__file__).resolve().parent

MODULES = [
    "main",
    "solve_v2",
    "solve_v3",
    "solve_v4",
    "solve_v5",
    "solve_v6",
    "solve_final",
    "solve_fusion",
    "solve_rapid",
]


extensions = [
    Extension(name, [str(ROOT / f"{name}.py")])
    for name in MODULES
]


setup(
    name="hideandseek-cython-build",
    py_modules=[],
    ext_modules=cythonize(
        extensions,
        force=True,
        compiler_directives={
            "language_level": "3",
            "annotation_typing": False,
        },
    ),
)
