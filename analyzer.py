"""Dependency-free, read-only checks for local source trees."""
import argparse
import json
import os
import sys
from pathlib import Path
from html import escape

SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'dist', 'build'}
TEXT_EXTENSIONS = {'.py', '.js', '.ts', '.tsx', '.jsx', '.json', '.md', '.html', '.css'}
MAX_FILE_BYTES = 1_000_000
RULES = frozenset({'trailing-whitespace', 'python-tab', 'missing-final-newline'})


def iter_source_paths(root: Path, skip_dirs):
    """Prune excluded directories before descent; preserve sorted path order."""
    paths = []
    for directory, dirs, files in os.walk(root, topdown=True, followlinks=False):
        dirs[:] = [name for name in dirs if name not in skip_dirs]
        paths.extend(Path(directory) / name for name in files if name not in skip_dirs)
    yield from sorted(paths)


def analyze_content(filename: str, content: str, *, rules=None) -> list:
    """Analyze decoded text without filesystem access or code execution."""
    active_rules = RULES if rules is None else frozenset(rules)
    if active_rules - RULES:
        raise ValueError('Unknown rules: ' + ', '.join(sorted(active_rules - RULES)))
    content = content.replace('\r\n', '\n').replace('\r', '\n')
    findings = []
    for line_number, line in enumerate(content.splitlines(), 1):
        if 'trailing-whitespace' in active_rules and line.rstrip(' \t') != line:
            findings.append({'file': filename, 'line': line_number, 'rule': 'trailing-whitespace'})
        if 'python-tab' in active_rules and '\t' in line and Path(filename).suffix.lower() == '.py':
            findings.append({'file': filename, 'line': line_number, 'rule': 'python-tab'})
    if 'missing-final-newline' in active_rules and content and not content.endswith('\n'):
        findings.append({'file': filename, 'line': len(content.splitlines()), 'rule': 'missing-final-newline'})
    return findings


def analyze(root: Path, *, rules=None, exclude_dirs=()) -> dict:
    """Report basic hygiene findings without modifying any files."""
    active_rules = RULES if rules is None else frozenset(rules)
    if active_rules - RULES:
        raise ValueError('Unknown rules: ' + ', '.join(sorted(active_rules - RULES)))
    skip_dirs = SKIP_DIRS.union(exclude_dirs)
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f'Not a directory: {root}')
    findings = []
    scanned = 0
    skipped = dict.fromkeys(('symlink', 'not_regular_file', 'unsupported_extension', 'too_large', 'unreadable'), 0)
    for path in iter_source_paths(root, skip_dirs):
        if path.is_symlink():
            skipped['symlink'] += 1
            continue
        if not path.is_file():
            skipped['not_regular_file'] += 1
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            skipped['unsupported_extension'] += 1
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                skipped['too_large'] += 1
                continue
            content = path.read_text(encoding='utf-8')
        except (OSError, UnicodeError):
            skipped['unreadable'] += 1
            continue
        scanned += 1
        relative = path.relative_to(root).as_posix()
        findings.extend(analyze_content(relative, content, rules=active_rules))
    return {'root': str(root), 'files_scanned': scanned, 'findings': findings, 'skipped_files': skipped}


def render_html(result: dict) -> str:
    """Render a standalone report without scripts or external resources."""
    def cell(value):
        return escape(str(value), quote=True)

    findings = ''.join(
        f"<tr><td>{cell(item['file'])}</td><td>{cell(item['line'])}</td>"
        f"<td>{cell(item['rule'])}</td></tr>"
        for item in result['findings']
    ) or '<tr><td colspan="3">No findings</td></tr>'
    skipped = ''.join(
        f"<tr><th scope=\"row\">{cell(reason)}</th><td>{cell(count)}</td></tr>"
        for reason, count in sorted(result['skipped_files'].items())
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>DevPilot AI report</title>'
        '<style>body{font:1rem/1.5 system-ui,sans-serif;max-width:70rem;'
        'margin:2rem auto;padding:0 1rem;color:#172033;background:#fff}'
        'table{border-collapse:collapse;width:100%;margin-bottom:2rem}'
        'th,td{text-align:left;padding:.6rem;border:1px solid #aab4c2;'
        'overflow-wrap:anywhere}th{background:#eef2f7}</style></head><body><main>'
        '<h1>DevPilot AI report</h1>'
        f"<p>Files scanned: {cell(result['files_scanned'])} | "
        f"Findings: {len(result['findings'])}</p>"
        '<h2>Findings</h2><table><caption>Source hygiene findings</caption>'
        '<thead><tr><th scope="col">File</th><th scope="col">Line</th>'
        '<th scope="col">Rule</th></tr></thead>'
        f'<tbody>{findings}</tbody></table>'
        '<h2>Skipped files</h2><table><caption>Counts by reason</caption>'
        '<thead><tr><th scope="col">Reason</th><th scope="col">Count</th></tr></thead>'
        f'<tbody>{skipped}</tbody></table></main></body></html>'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='Read-only source hygiene analyzer')
    parser.add_argument('path', nargs='?', default='.', help='Directory to inspect')
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument('--json', action='store_true', help='Output JSON')
    formats.add_argument('--html', action='store_true', help='Output standalone HTML')
    parser.add_argument('--fail-on-findings', action='store_true',
                        help='Exit with status 1 when any findings are detected')
    parser.add_argument('--rule', action='append', choices=sorted(RULES),
                        help='Enable only this rule; repeat to select multiple rules')
    parser.add_argument('--exclude-dir', action='append', default=[],
                        help='Additional directory name to skip; repeat as needed')
    args = parser.parse_args()
    try:
        result = analyze(Path(args.path), rules=args.rule, exclude_dirs=args.exclude_dir)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    elif args.html:
        print(render_html(result))
    else:
        print(f"Scanned {result['files_scanned']} files; {len(result['findings'])} findings")
        print('Skipped files: ' + ', '.join(f'{reason}={count}' for reason, count in result['skipped_files'].items()))
        for item in result['findings']:
            print(f"{item['file']}:{item['line']}: {item['rule']}")
    if args.fail_on_findings and result['findings']:
        sys.exit(1)


if __name__ == '__main__':
    main()
