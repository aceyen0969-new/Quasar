from setuptools import Extension, setup

setup(
    name="quasar-security-engine",
    version="0.1.0",
    packages=["security"],
    ext_modules=[
        Extension(
            "security._native_detector",
            ["security/native_detector.cpp"],
            language="c++",
            extra_compile_args=["-std=c++17"],
        )
    ],
)