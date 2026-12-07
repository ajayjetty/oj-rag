"""Package metadata. Kept in setup.py (not pyproject [project]) so it installs with older setuptools too."""
from setuptools import setup

setup(
    name="oj-rag",
    version="0.15.0",
    description="Multi-agent retrieval over messy company files: documents, scans, spreadsheets, CSVs and email, with cited answers.",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    license="MIT",
    python_requires=">=3.9",
    packages=["ojrag"],
    install_requires=["pypdf>=3.0", "openpyxl>=3.0", "python-docx>=0.8"],
    extras_require={"model": ["anthropic"], "postgres": ["psycopg[binary]"], "mysql": ["PyMySQL"],
                    "sqlserver": ["pyodbc"]},
    entry_points={"console_scripts": ["ojrag=ojrag.cli:main"]},
)
