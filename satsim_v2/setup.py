from setuptools import setup, find_packages

setup(
    name="satsim_v2",
    version="2.0.0",
    description="High-fidelity spacecraft simulation framework",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "numpy>=1.24.0",
        "scipy>=1.10.0",
        "pyyaml>=6.0",
        "lxml>=4.9.0",
        "jsonschema>=4.17.0",
        "rich>=13.0.0",
        "click>=8.1.0",
    ],
    extras_require={
        "dev": ["pytest>=7.3.0"],
    },
    entry_points={
        "console_scripts": [
            "satsim_v2=cli.console:main",
        ],
    },
)
