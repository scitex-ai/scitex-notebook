# Changelog

All notable changes to `scitex-notebook` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.5] - 2027-01-02

- Keep the `%` operator at the start of a continued Python expression when exporting a notebook.

## [0.3.4] - 2027-01-02

- Keep lines that start with `!` or `%` inside triple-quoted strings when exporting notebooks to Python.
- Fix notebook exports when a command line contains a lone quote.

## [0.3.3] - 2027-01-02

- Fix Python exports from notebooks that import inside functions, use multiline imports, or use `__future__` imports.

## [0.3.2] - 2027-01-02

- Keep imports from SciTeX packages such as `scitex_clew` when exporting a notebook in unified mode.
- Keep Matplotlib imports such as `Normalize` and custom pyplot aliases in unified exports.

## [0.3.1] - 2027-01-02

- Fix unified notebook conversion so nested file reads and parenthesized `plt.show()` calls produce valid Python.

## [0.3.0] - 2027-01-02

- Use `scitex-notebook trace-file` to find the Jupyter cells that produced a file from recorded Clew file reads and writes.
- Follow the Tokyo temperature notebook in the README to try file tracing with public weather data.

## [0.2.0] - 2026-12-31

- Install Bash, Zsh, or Fish tab completion with `scitex-notebook completion install --shell <shell>`. The command prints the drop-in path for your shell to source and leaves startup files untouched.
- Use `scitex-notebook completion status` to check whether a drop-in is installed, or `print-shell-completion` to print the script.
- Test collection leaves site-packages and coverage environment variables alone. Subprocess coverage is configured in `pyproject.toml`.

## [0.1.2]

- Initial CHANGELOG entry — see git log for prior history.
