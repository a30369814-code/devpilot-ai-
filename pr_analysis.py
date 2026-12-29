"""Pure analysis of changed PR files; transport is supplied by the caller."""
from pathlib import PurePosixPath

from analyzer import MAX_FILE_BYTES, SKIP_DIRS, TEXT_EXTENSIONS, analyze_content


def analyze_pr_files(changes, read_file, *, exclude_dirs=(), enumeration_complete=True):
    """Read full bytes at a caller-pinned head; never execute source.

    read_file(path) returns bytes or raises OSError for unavailable content.
    The caller must exclude non-regular objects and set enumeration_complete
    to False if enumeration failed or was truncated.
    Findings describe whole files, not only changed lines.
    """
    findings = []
    skipped = dict.fromkeys(
        ('removed', 'excluded', 'unsupported_extension', 'too_large',
         'unavailable', 'undecodable'), 0)
    scanned = 0
    excluded = SKIP_DIRS.union(exclude_dirs)
    for change in changes:
        name = change['filename']
        path = PurePosixPath(name)
        if change['status'] == 'removed':
            skipped['removed'] += 1
            continue
        if path.is_absolute() or '..' in path.parts or excluded.intersection(path.parts):
            skipped['excluded'] += 1
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            skipped['unsupported_extension'] += 1
            continue
        try:
            raw = read_file(name)
        except OSError:
            skipped['unavailable'] += 1
            continue
        if len(raw) > MAX_FILE_BYTES:
            skipped['too_large'] += 1
            continue
        try:
            content = raw.decode('utf-8')
        except UnicodeError:
            skipped['undecodable'] += 1
            continue
        scanned += 1
        findings.extend(analyze_content(name, content))
    return {'files_scanned': scanned, 'findings': findings,
            'skipped_files': skipped, 'scope': 'whole-file',
            'enumeration_complete': enumeration_complete,
            'complete': enumeration_complete and not any(skipped[key] for key in
                                ('unavailable', 'undecodable', 'too_large'))}
