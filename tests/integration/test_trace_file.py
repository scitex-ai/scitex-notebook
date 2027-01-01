"""Exercise the trace CLI against a real Clew store and IPython cells."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from scitex_dev.store.testing import ephemeral_cluster_dsn


@pytest.fixture
def recorded_cells(tmp_path):
    project = tmp_path
    program = """
from IPython.core.interactiveshell import InteractiveShell
from scitex_clew import record_input, record_output
from pathlib import Path

shell = InteractiveShell.instance()
shell.user_ns.update(Path=Path, record_input=record_input, record_output=record_output)
shell.run_cell("%load_ext scitex_notebook", store_history=True).raise_error()
for code in (
    'Path("values.txt").write_text("first"); record_output("values.txt")',
    'record_input("values.txt"); Path("unused.txt").write_text("spare"); record_output("unused.txt")',
    'record_input("values.txt"); Path("figure.txt").write_text(Path("values.txt").read_text()); record_output("figure.txt")',
    'Path("values.txt").write_text("later"); record_output("values.txt")',
):
    shell.run_cell(code, store_history=True).raise_error()
"""
    root = Path(__file__).resolve().parents[2]
    notebook = project / "experiment.ipynb"
    notebook.write_text('{"cells":[],"metadata":{},"nbformat":4,"nbformat_minor":5}')
    with ephemeral_cluster_dsn() as dsn:
        env = {
            **os.environ,
            "SCITEX_STORE_DSN": dsn,
            "SCITEX_PROJECT_ROOT": str(project),
            "SCITEX_NOTEBOOK_PATH": str(notebook),
            "PYTHONPATH": str(root / "src"),
        }
        subprocess.run(
            [sys.executable, "-B", "-c", program], cwd=project, env=env, check=True
        )
        yield project, env


def test_trace_file_filters_unused_and_later_cells(recorded_cells):
    # Arrange
    project, env = recorded_cells
    command = [
        sys.executable,
        "-B",
        "-m",
        "scitex_notebook",
        "trace-file",
        "figure.txt",
        "--json",
    ]

    # Act
    output = subprocess.check_output(command, cwd=project, env=env, text=True)
    result = json.loads(output)

    # Assert
    assert [
        (cell["execution_count"], [Path(p).name for p in cell["writes"]])
        for cell in result["cells"]
    ] == [(2, ["values.txt"]), (4, ["figure.txt"])]


def test_trace_file_refuses_bytes_without_a_recorded_producer(recorded_cells):
    # Arrange
    project, env = recorded_cells
    (project / "figure.txt").write_text("changed outside the notebook")
    command = [
        sys.executable,
        "-B",
        "-m",
        "scitex_notebook",
        "trace-file",
        "figure.txt",
    ]

    # Act
    result = subprocess.run(
        command, cwd=project, env=env, capture_output=True, text=True
    )

    # Assert
    assert (result.returncode, result.stderr.strip()) == (
        1,
        "Error: No Clew run produced the current contents of this file.",
    )


@pytest.mark.e2e
def test_trace_file_after_jupyter_kernel_run(tmp_path):
    # Arrange
    pytest.importorskip("ipykernel")
    pytest.importorskip("nbclient")
    root = Path(__file__).resolve().parents[2]
    notebook = tmp_path / "example.ipynb"
    program = r"""
import nbformat
from nbclient import NotebookClient

def cell(source, name):
    return nbformat.v4.new_code_cell(source, id=name)

cells = [
    cell("%load_ext scitex_notebook", "setup"),
    cell('from pathlib import Path\nfrom scitex_clew import record_input, record_output', "imports"),
    cell('Path("a.txt").write_text("data"); record_output("a.txt")', "producer"),
    cell('record_input("a.txt"); Path("b.txt").write_text("result"); record_output("b.txt")', "consumer"),
]
notebook = nbformat.v4.new_notebook(cells=cells)
nbformat.write(notebook, "example.ipynb")
NotebookClient(notebook, kernel_name="python3", timeout=60).execute()
"""
    command = [
        sys.executable,
        "-B",
        "-m",
        "scitex_notebook",
        "trace-file",
        "b.txt",
        "--json",
    ]

    # Act
    with ephemeral_cluster_dsn() as dsn:
        env = {
            **os.environ,
            "SCITEX_STORE_DSN": dsn,
            "SCITEX_PROJECT_ROOT": str(tmp_path),
            "SCITEX_NOTEBOOK_PATH": str(notebook),
            "PYTHONPATH": str(root / "src"),
        }
        subprocess.run(
            [sys.executable, "-B", "-c", program], cwd=tmp_path, env=env, check=True
        )
        output = subprocess.check_output(command, cwd=tmp_path, env=env, text=True)
    result = json.loads(output)

    # Assert
    assert [cell["execution_count"] for cell in result["cells"]] == [3, 4]
