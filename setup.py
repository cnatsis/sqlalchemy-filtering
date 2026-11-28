import setuptools

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setuptools.setup(
    name="sqlalchemy-filtering",
    version="0.2.0",
    author="Christos Natsis",
    author_email="christos_na@hotmail.com",
    description="SQLAlchemy query filtering and sorting wrapper in JSON format.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/cnatsis/sqlalchemy-filtering",
    project_urls={
        "Issues Tracker": "https://github.com/cnatsis/sqlalchemy-filtering/issues",
    },
    install_requires=[
        'sqlalchemy>=1.4',
    ],
    extras_require={
        'postgresql': ['psycopg2>=2.9.13'],
        'mysql': ['mysqlclient>=2.3.2'],
        'test': ['pytest>=9.2.0'],
    },
    zip_safe=True,
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Programming Language :: Python :: 3.14",
        "Programming Language :: Python :: 3.15",
        "License :: OSI Approved :: Apache Software License",
        "Operating System :: OS Independent",
        "Topic :: Database",
    ],
    packages=["sqlalchemy_filtering"],
    python_requires=">=3.10",
    license='Apache License, Version 2.0',
)
