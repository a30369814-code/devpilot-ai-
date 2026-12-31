# PR integration acceptance checklist

The analysis core from PR #16 is merged into main and transport-independent. It is not a usable GitHub client yet. `analyze_pr_files` in `pr_analysis.py` accepts changed-file records, a caller-supplied byte reader and an enumeration-completeness flag. The caller remains responsible for pinned regular-file reads and complete enumeration.

## Transport acceptance criteria

- Resolve the PR head repository and immutable commit SHA before reading files. Never substitute the base repository for an inaccessible fork.
- Enumerate changed files across pages; compare the returned count with PR metadata and mark enumeration incomplete on truncation or errors. Recheck the head SHA after enumeration to detect concurrent updates.
- Resolve regular-file metadata at the pinned SHA before fetching bytes; reject symlinks and submodules. Enforce the size limit before downloading where metadata permits.
- Convert unavailable content into an explicit incomplete result; never treat a failed fetch as an empty file.
- Keep findings scoped to whole files, not necessarily introduced lines. Do not execute fetched source or post comments.

## Verification matrix

| Scenario | Expected result |
| --- | --- |
| Multiple pages | Every eligible changed file is analyzed once |
| Head changes during enumeration | Incomplete result or bounded retry |
| Fork inaccessible | Incomplete result, no fallback to base |
| Rate limit or truncated listing | Incomplete enumeration |
| Symlink or submodule | No content fetch |
| Oversized or invalid UTF-8 content | Explicit skip and incomplete analysis |
| Removed file | No content fetch |

Use mocked transport responses for regression tests. Do not log tokens or source contents. The transport acceptance criteria describe future work, not implemented network capabilities.
