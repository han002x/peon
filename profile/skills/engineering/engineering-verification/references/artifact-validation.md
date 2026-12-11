# Artifact integrity gate

Use the public task instructions to create `artifact_manifest.json` before solving. Do not derive the required filenames or required members from the candidate. Put the manifest and validation report in the working/evidence directory outside the final submission. Run against the actual final delivered directory (including any copied or restored candidate), not staging files.

```json
{"files":[{"path":"results.csv","columns":["case","value"],"rows":2,"numeric_columns":["value"]},{"path":"report.zip","members":[{"path":"output/report.md"},{"path":"output/data.json","schema":{"type":"object","required":["revision"]}}]}]}
```

```sh
python3 <engineering-verification-skill-dir>/scripts/verify_artifacts.py <delivered-dir> <artifact_manifest.json> > artifact_report.json
```

## Exit status and fingerprints

CLI exits 0 if all automatic checks pass, 1 for failed or unresolved checks, 2 for invalid contract or root (stderr diagnostic, no JSON). Inspect the JSON rows and exit status. File presence alone is not completion. The script is read-only. Each inspected file/member has a SHA-256 fingerprint.

Pin optional `sha256` to a separately saved final-candidate fingerprint to detect stale outputs, not to a hash derived from the unchecked submission itself.

## Paths and archive membership

`files` is a nonempty list of file specifications. Paths are exact relative POSIX paths within the supplied root. Do not use aliases, symlinks, duplicate paths or traversal. Unlisted loose files are not inspected. Compare actual path sets separately if the task mandates exact loose-file membership. ZIPs require a complete `members` list with exact file names.

Extra/missing/duplicate entries (including explicit directory entries) fail. Packages are never extracted. Member rows are checked from the actual archive bytes, using the same payload parser as loose files. Archive membership passing alone is not enough. Nested ZIPs are unresolved. Inspection is bounded to 32 MiB per file/member, 128 MiB total declared uncompressed ZIP contents, and 1,000 members.

Larger artifacts need a separate authorized checker. Run on a quiescent directory, not a concurrently modified output.

## Supported formats and schemas

The script supports these formats:

- Nonblank UTF-8 text/Markdown.
- Strict JSON with no duplicate keys or non-finite numbers.
- Headered comma-separated CSV with nonblank unique headers and consistent row width.

Optional ordered `columns`, exact data `rows`, and `numeric_columns` enforce explicit CSV criteria. Numeric columns require finite values. Generic text columns are not scanned for placeholders.

JSON supports optional inline Draft 2020-12 `schema` when `jsonschema` is installed. The script rejects reference/identifier keywords and does not assert format annotations. No fetching schemas or running executables/macros. Unknown formats, missing schema parser, encrypted ZIPs and inspection limits remain unresolved.

When a specialist document/solver interpreter lacks `jsonschema`, first check whether an already authorized local interpreter has it and rerun the same read-only artifact gate on the same final bytes there. Record both environments and reports. Do not waive a JSON schema requirement merely because the document-native environment could parse the Word or IFC member.

This is not a full schema engine, document completeness check, or physics verification.

## Native-parser disposition

For PDF, Office, IFC, drawings or other unsupported payloads, independently open the actual delivered file (or actual archive member bytes using a safe in-memory/native-parser workflow) with an available appropriate parser or viewer. Check the task-specific pages/sheets/fields/geometry and required formulas. Record the file fingerprint, tool/method, exact observed evidence, and status.

Keep the automated report intact. Separately record the manual/native verification disposition. Resolve an unsupported-format finding only with applicable independent evidence. Do not treat a file extension, magic bytes or unavailable tool as a pass. If no parser/viewer is available, leave it unresolved. Obtain authorization before installing dependencies. Never execute active document content.

A passing automatic gate says nothing about engineering correctness, complete requirements coverage, or licensing/certification.
