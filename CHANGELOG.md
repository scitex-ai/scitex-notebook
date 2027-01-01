# Changelog

All notable changes to `scitex-notebook` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `scitex-notebook trace-file` identifies the recorded notebook cells and files behind an output using Clew.

## [0.2.0] - 2026-12-31

- Install Bash, Zsh, or Fish tab completion with `scitex-notebook completion install --shell <shell>`. The command prints the drop-in path for your shell to source and leaves startup files untouched.
- Use `scitex-notebook completion status` to check whether a drop-in is installed, or `print-shell-completion` to print the script.
- Test collection leaves site-packages and coverage environment variables alone. Subprocess coverage is configured in `pyproject.toml`.

## [0.1.2]

- Initial CHANGELOG entry — see git log for prior history.
