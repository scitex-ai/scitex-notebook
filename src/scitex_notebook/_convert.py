#!/usr/bin/env python3
"""Convert Jupyter notebooks to SciTeX-compatible Python scripts."""

from __future__ import annotations

import ast
import re
import tokenize
from collections import Counter
from io import StringIO
from pathlib import Path
from typing import List, Union

from ._compile import compile_notebook
from ._parse import get_code_cells, parse_notebook

# IPython magic patterns to strip
_MAGIC_RE = re.compile(r"[ \t\f]*[%!]")
_STATEMENT_SEPARATOR = re.compile(rb"(?:[ \t\f]|\\\r?\n)*(;)(?:[ \t\f]|\\\r?\n)*")


def convert_notebook(
    path: Union[str, Path],
    output: Union[str, Path, None] = None,
    order: str = "cell",
    mode: str = "per_cell",
    *,
    db=None,
) -> str:
    """Convert a .ipynb notebook to a .py script with @stx.session.

    Parameters
    ----------
    path : str or Path
        Path to the .ipynb file.
    output : str or Path, optional
        Output .py file path. If None, returns string only.
    order : str
        Cell ordering: "cell" (notebook order) or "dag" (execution order
        from clew DB timestamps).
    mode : str
        Conversion mode:

        - "per_cell": Each code cell becomes a separate @stx.session function (default).
        - "unified": All cells merged into a single @stx.session main() function.
          Markdown cells become comments, imports are hoisted, and common
          notebook patterns (plt.show, pd.read_csv, etc.) are converted to
          SciTeX equivalents (stx.io.save/load).
    db : optional
        Pre-resolved clew DB handle, used only when ``order='dag'``.
        Exposed for testability so tests can inject a hand-rolled fake
        without patching internals.

    Returns
    -------
    str
        The generated Python script content.
    """
    path = Path(path)

    if mode == "unified":
        script = _convert_unified(path)
    elif order == "cell":
        script = _convert_cell_order(path)
    elif order == "dag":
        script = _convert_dag_order(path, db=db)
    else:
        raise ValueError(f"Invalid order: {order!r}. Must be 'cell' or 'dag'.")

    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(script, encoding="utf-8")

    return script


def _convert_unified(path: Path) -> str:
    """Convert notebook into a single @stx.session main() function.

    - Markdown cells become block comments
    - Imports are hoisted to module level
    - Code is merged into main() body
    - Common IO patterns are converted to stx.io equivalents
    """
    all_cells = parse_notebook(path)
    imports: List[str] = []
    future_imports: List[str] = []
    body_lines: List[str] = []
    has_plt = False

    for cell in all_cells:
        if cell["cell_type"] == "markdown":
            # Convert markdown to comments
            md_text = cell["source"].strip()
            if not md_text:
                continue
            body_lines.append("")
            for md_line in md_text.splitlines():
                body_lines.append(f"    # {md_line}")
            body_lines.append("")

        elif cell["cell_type"] == "code":
            source = _clean_source(cell["source"])
            if not source.strip():
                continue

            # Separate imports from body code
            cell_futures, source = _extract_future_imports(source)
            future_imports.extend(cell_futures)
            cell_imports, cell_body = _separate_imports(source)
            imports.extend(cell_imports)

            if cell_body.strip():
                # Apply SciTeX conversions
                cell_body = _apply_conversions(cell_body)
                body_lines.append("")
                body_lines.extend(_indent_source(cell_body))

            # Track matplotlib usage
            if "plt." in source or "matplotlib" in source:
                has_plt = True

    # Deduplicate imports
    seen = set()
    unique_imports = []
    for imp in imports:
        if imp not in seen:
            seen.add(imp)
            unique_imports.append(imp)

    # Future directives have to precede the generated SciTeX import.
    lines = [
        "#!/usr/bin/env python3",
        f'"""Converted from {path.name} using scitex notebook convert --mode unified."""',
        "",
        *dict.fromkeys(future_imports),
        "import scitex as stx",
    ]

    # The generated header defines stx, and the session injects pyplot as plt.
    lines.extend(
        imp
        for imp in unique_imports
        if " ".join(imp.split())
        not in {
            "import scitex as stx",
            "import matplotlib.pyplot as plt",
            "from matplotlib import pyplot as plt",
        }
    )

    lines.append("")
    lines.append("")

    # Build injected parameters
    injected = ["    CONFIG=stx.INJECTED,", "    logger=stx.INJECTED,"]
    if has_plt:
        injected.append("    plt=stx.INJECTED,")

    lines.append("@stx.session(seed=42)")
    lines.append("def main(")
    lines.extend(injected)
    lines.append("):")
    lines.append(f'    """Analysis pipeline converted from {path.name}."""')

    # Add body
    lines.extend(body_lines)

    lines.append("")
    lines.append("    return 0")
    lines.append("")
    lines.append("")
    lines.append('if __name__ == "__main__":')
    lines.append("    main()")
    lines.append("")
    lines.append("# EOF")
    lines.append("")

    return "\n".join(lines)


def _extract_future_imports(source: str) -> tuple[list[str], str]:
    """Extract real future statements and leave any neighboring code in place."""
    try:
        statements = ast.parse(source).body
    except SyntaxError:
        return [], source

    data = source.encode("utf-8")
    line_starts = [0, *(match.end() for match in re.finditer(b"\n", data))]
    future_imports = []
    edits = []
    for index, node in enumerate(statements):
        if (
            not isinstance(node, ast.ImportFrom)
            or node.level
            or node.module != "__future__"
        ):
            continue

        start = line_starts[node.lineno - 1] + node.col_offset
        end = line_starts[node.end_lineno - 1] + node.end_col_offset
        future_imports.append(ast.unparse(node))

        # Absorb a following semicolon and its padding. If this statement ends
        # the logical line, also remove any separator that joins it to its predecessor.
        right = _STATEMENT_SEPARATOR.match(data, end)
        next_statement = statements[index + 1] if index + 1 < len(statements) else None
        if (
            right
            and next_statement
            and right.end()
            == line_starts[next_statement.lineno - 1] + next_statement.col_offset
        ):
            edits.append((start, right.end()))
            continue
        if right:
            end = right.end(1)
        if index:
            previous = statements[index - 1]
            previous_end = (
                line_starts[previous.end_lineno - 1] + previous.end_col_offset
            )
            if _STATEMENT_SEPARATOR.fullmatch(data, previous_end, start):
                start = previous_end
        edits.append((start, end))

    parts = []
    cursor = 0
    for start, end in edits:
        if start > cursor:
            parts.append(data[cursor:start])
        cursor = max(cursor, end)
    parts.append(data[cursor:])
    return future_imports, b"".join(parts).decode("utf-8")


def _separate_imports(source: str) -> tuple:
    """Move complete top-level import statements without changing nested scopes."""
    try:
        statements = ast.parse(source).body
    except SyntaxError:
        return [], source

    imports = []
    body_lines = source.split("\n")
    statement_boundaries = Counter(
        line for node in statements for line in {node.lineno, node.end_lineno}
    )
    for node in statements:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        # Semicolon-separated statements share lines. Leave their order intact.
        if (
            statement_boundaries[node.lineno] > 1
            or statement_boundaries[node.end_lineno] > 1
        ):
            continue
        start, end = node.lineno - 1, node.end_lineno
        imports.append("\n".join(body_lines[start:end]))
        body_lines[start:end] = [""] * (end - start)
    return imports, "\n".join(body_lines)


def _apply_conversions(source: str) -> str:
    """Rewrite supported Python calls while preserving comments and formatting."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source

    # AST columns count UTF-8 bytes, even when the code contains non-ASCII text.
    data = source.encode("utf-8")
    line_starts = [0, *(match.end() for match in re.finditer(b"\n", data))]

    edits = []
    for node in ast.walk(tree):
        call = node.value if isinstance(node, ast.Expr) else node
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
            continue
        if not isinstance(call.func.value, ast.Name) or call.keywords:
            continue
        owner, method = call.func.value.id, call.func.attr
        if (owner, method) == ("plt", "show") and not call.args:
            # Leave a no-op expression so any surrounding parentheses stay valid.
            if isinstance(node, ast.Expr):
                edits.append((call, "None"))
            continue
        if isinstance(node, ast.Expr) or not call.args:
            continue
        path = call.args[0]
        if not isinstance(path, ast.Constant) or not isinstance(path.value, str):
            continue
        filename = ast.get_source_segment(source, path)
        if len(call.args) == 1 and (owner, method) in {
            ("pd", "read_csv"),
            ("np", "load"),
        }:
            edits.append((call, f"stx.io.load({filename})"))
        elif len(call.args) == 1 and (owner, method) == ("plt", "savefig"):
            edits.append((call, f"stx.io.save(fig, {filename})"))
        elif len(call.args) == 1 and method == "to_csv":
            edits.append((call, f"stx.io.save({owner}, {filename})"))
        elif len(call.args) == 2 and (owner, method) == ("np", "save"):
            value = call.args[1]
            if not isinstance(value, ast.Starred):
                converted = _apply_conversions(ast.unparse(value))
                edits.append((call, f"stx.io.save({converted}, {filename})"))

    spans = [
        (
            line_starts[call.lineno - 1] + call.col_offset,
            line_starts[call.end_lineno - 1] + call.end_col_offset,
            replacement,
        )
        for call, replacement in edits
    ]
    pieces = []
    cursor = 0
    for start, end, replacement in sorted(spans):
        # An enclosing np.save has already converted the calls in its argument.
        if start >= cursor:
            pieces.extend((data[cursor:start], replacement.encode("utf-8")))
            cursor = end
    pieces.append(data[cursor:])
    return b"".join(pieces).decode("utf-8")


def _convert_cell_order(path: Path) -> str:
    """Convert notebook in cell index order."""
    cells = get_code_cells(path)
    lines = _script_header(path)

    for cell in cells:
        source = _clean_source(cell["source"])
        if not source.strip():
            continue

        idx = cell["index"]
        func_name = f"cell_{idx:02d}"

        lines.append("")
        lines.append("@stx.session")
        lines.append(f"def {func_name}():")
        lines.extend(_indent_source(source))
        lines.append("    return 0")
        lines.append("")
        lines.append(f"{func_name}()")
        lines.append("")

    return "\n".join(lines)


def _convert_dag_order(path: Path, *, db=None) -> str:
    """Convert notebook in DAG execution order from clew DB."""
    compiled = compile_notebook(path, db=db)

    if not compiled.execution_order:
        # No execution history; fall back to cell order
        return _convert_cell_order(path)

    return compiled.to_script()


def _string_continuation_lines(source: str) -> set[int]:
    """Find lines whose leading whitespace belongs to a string token."""
    protected = set()
    interpolated_starts = []
    try:
        for token in tokenize.generate_tokens(StringIO(source).readline):
            kind = tokenize.tok_name[token.type]
            if kind in {"FSTRING_START", "TSTRING_START"}:
                interpolated_starts.append(token.start[0])
            elif kind in {"FSTRING_END", "TSTRING_END"}:
                start = interpolated_starts.pop()
                protected.update(range(start + 1, token.end[0] + 1))
            elif token.type == tokenize.STRING:
                protected.update(range(token.start[0] + 1, token.end[0] + 1))
    except (tokenize.TokenError, IndentationError):
        # Non-Python notebook syntax may prevent tokenizing the whole cell.
        pass
    return protected


def _indent_source(source: str) -> list[str]:
    """Indent a cell without adding or removing whitespace inside literals."""
    protected = _string_continuation_lines(source)
    return [
        line if number in protected else f"    {line}" if line.strip() else ""
        for number, line in enumerate(source.split("\n"), start=1)
    ]


def _clean_source(source: str) -> str:
    """Strip IPython magics outside string literals."""
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    lines = source.split("\n")
    commands = set()
    for number, line in enumerate(lines, start=1):
        match = _MAGIC_RE.match(line)
        if match:
            commands.add((number, match.end() - 1))

    # The command body may contain quotes or other syntax that Python cannot scan.
    # Remove each command as soon as its leading token is recognized, then rescan.
    while commands:
        at_statement_start = True
        try:
            tokens = tokenize.generate_tokens(StringIO("\n".join(lines)).readline)
            for token in tokens:
                if token.type in {
                    tokenize.NL,
                    tokenize.COMMENT,
                    tokenize.INDENT,
                    tokenize.DEDENT,
                }:
                    continue
                if (
                    at_statement_start
                    and token.start in commands
                    and token.string in {"%", "!"}
                ):
                    lines[token.start[0] - 1] = ""
                    commands.remove(token.start)
                    break
                # NL marks a physical line break inside a continued expression.
                at_statement_start = token.type == tokenize.NEWLINE
            else:
                break
        except (tokenize.TokenError, IndentationError):
            break

    return "\n".join(lines)


def _script_header(path: Path) -> List[str]:
    """Generate script header."""
    return [
        "#!/usr/bin/env python3",
        f'"""Converted from {path.name}."""',
        "",
        "import scitex as stx",
        "",
    ]


# EOF
