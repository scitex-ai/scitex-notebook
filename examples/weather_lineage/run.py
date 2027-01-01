"""Run a five-cell weather notebook and reconstruct one figure's file ancestry."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

import nbformat
from scitex_notebook import compile_notebook


NOTEBOOK = Path("tokyo.ipynb").resolve()
CELLS = {
    "figure": ("気温の図を保存", """from plot import draw
draw(read_csv("temperature.csv"), "temperature.png")
record_output("temperature.png")"""),
    "humidity": ("湿度を集計", """rows = read_csv("hourly.csv")
write_csv("humidity.csv", [[r["time"], r["humidity"]] for r in rows],
          ["time", "humidity"])"""),
    "import": ("気象データを読む", """hourly = json.loads(read("weather.json"))["hourly"]
write_csv("hourly.csv", zip(hourly["time"], hourly["temperature_2m"],
                            hourly["relative_humidity_2m"]),
          ["time", "temperature", "humidity"])"""),
    "range": ("最高・最低気温", """values = [float(r["temperature"]) for r in read_csv("temperature.csv")]
write_csv("extremes.csv", [[min(values), max(values)]], ["minimum", "maximum"])"""),
    "temperature": ("気温だけを取り出す", """rows = read_csv("hourly.csv")
write_csv("temperature.csv", [[r["time"], r["temperature"]] for r in rows],
          ["time", "temperature"])"""),
}
ORDER = ["import", "humidity", "temperature", "range", "figure"]


class History:
    """Local history adapter that actually records each cell's file accesses."""

    def __init__(self):
        self.runs = []
        self.files = {}

    def list_runs(self, limit=1000):
        return self.runs[-limit:]

    def get_file_hashes(self, session_id, role):
        return self.files[session_id][role]

    def run(self, cell):
        started = datetime.now(timezone.utc).isoformat()
        inputs, outputs = {}, {}

        def read(name):
            data = Path(name).read_bytes()
            inputs[name] = sha256(data).hexdigest()
            return data

        def record_output(name):
            outputs[name] = sha256(Path(name).read_bytes()).hexdigest()

        def write_csv(name, rows, header):
            buffer = StringIO()
            writer = csv.writer(buffer)
            writer.writerow(header)
            writer.writerows(rows)
            Path(name).write_text(buffer.getvalue())
            record_output(name)

        scope = {"json": json, "read": read, "write_csv": write_csv,
                 "read_csv": lambda name: list(csv.DictReader(read(name).decode().splitlines())),
                 "record_output": record_output}
        exec(compile(cell.source, f"{NOTEBOOK.name}:{cell.id}", "exec"), scope)
        self.files[cell.id] = {"input": inputs, "output": outputs}
        self.runs.append({"session_id": cell.id, "started_at": started,
                          "metadata": json.dumps({"notebook_path": str(NOTEBOOK)})})


def ancestors(dag, target):
    selected = {target}
    pending = [target]
    while pending:
        child = pending.pop()
        for parent, children in dag.items():
            if child in children and parent not in selected:
                selected.add(parent)
                pending.append(parent)
    return selected


def main():
    page = nbformat.v4.new_notebook()
    cells = {}
    for name, (title, source) in CELLS.items():
        page.cells.append(nbformat.v4.new_markdown_cell(title))
        cells[name] = nbformat.v4.new_code_cell(source, id=name)
        page.cells.append(cells[name])
    history = History()
    for number, name in enumerate(ORDER, 1):
        history.run(cells[name])
        cells[name].execution_count = number
    nbformat.write(page, NOTEBOOK)
    compiled = compile_notebook(NOTEBOOK, db=history)
    figure_file = "temperature.png"
    target, = [name for name in compiled.execution_order if figure_file in history.files[name]["output"]]
    selected = ancestors(compiled.dag, target)
    edges = [
        [parent, child, filename]
        for parent, children in compiled.dag.items()
        for child in children
        for filename in history.files[parent]["output"].keys() & history.files[child]["input"].keys()
    ]
    assert compiled.execution_order == ORDER
    assert [row for row in edges if row[1] in selected] == [
        ["import", "temperature", "hourly.csv"], ["temperature", "figure", "temperature.csv"]]
    assert selected == {"import", "temperature", "figure"}
    assert sum(1 for _ in Path("temperature.csv").open()) - 1 == 8760
    Path("lineage.json").write_text(json.dumps({
        "page_order": list(CELLS), "execution_order": compiled.execution_order,
        "labels": {name: title for name, (title, _) in CELLS.items()},
        "edges": edges, "used": [name for name in compiled.execution_order if name in selected],
        "unused": [name for name in compiled.execution_order if name not in selected],
    }, ensure_ascii=False, indent=2) + "\n")
    print("Open-Meteo ERA5, Tokyo 2023 JST: 8,760 hourly temperatures.")
    print("temperature.png <- [5] figure <- temperature.csv <- [3] temperature"
          " <- hourly.csv <- [1] import")
    print("Executed but outside figure ancestry: [2] humidity, [4] range.")


if __name__ == "__main__":
    main()
