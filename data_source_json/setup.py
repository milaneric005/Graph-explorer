from setuptools import setup, find_packages

setup(
    name="graph-source-json",
    version="0.1",
    packages=find_packages(),
    install_requires=["graph-api"],
    entry_points={
        "graph.data_source": ["json_source=json_source.plugin:JsonDataSource"],
    },
    zip_safe=False,
)
