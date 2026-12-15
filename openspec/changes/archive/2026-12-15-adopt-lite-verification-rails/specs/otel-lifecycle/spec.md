## ADDED Requirements

### Requirement: OTLP endpoint validation error redaction

When `_validate_otlp_endpoint()` rejects a malformed OTLP endpoint with `ValueError`, it SHALL preserve the `"Invalid OTLP endpoint"` prefix, redact userinfo up to the last `@` before truncating at `?`, `#`, `;`, whitespace, or Unicode `Cc` control characters (C0, DEL, C1), and re-raise `urlparse()` (including Python 3.13 NFKC-netloc) and `parsed.port` `ValueError`s with `from None`.

#### Scenario: Redacting credentials, query strings, and fragments in OTLP ValueError

- **WHEN** `setup_tracing()` or `setup_metrics()` is called with a malformed OTLP endpoint containing secrets (such as `"https://alice:S3CR3T@collector:4318?token=TOK#frag"`, `"http://alice:S3;CRET@collector:4318"`, `"http://u:pa ss@collector:4318"`, `"http://u:pa/ss@collector:4318"`, `"http://u:p?w@collector:4318"`, `"http://u:p#w@collector:4318"`, `"http://u:PASS\u2100@collector:4318"`, `"http://u:PASS@collector:4318\x9b31m"`, `"ftp://admin:PASS@collector:4318"`, `"http://u:PASS@collector:99999"`, `"http://u:PASS@collector:4318\r\nAuthorization: Bearer TOK"`, or `"http://u:PASS@[::1"`)
- **THEN** `ValueError` is raised matching `"Invalid OTLP endpoint"`, zero secret substrings appear in `str(exc)`, `repr(exc)`, or `exc.__cause__`, and zero background OTel threads are leaked

#### Scenario: Non-string OTLP endpoints omit raw object representations

- **WHEN** `_validate_otlp_endpoint()` is called with a non-string value such as `0`, `False`, or a custom object
- **THEN** `ValueError` is raised matching `"Invalid OTLP endpoint"` showing only the type placeholder (for example `<int>`, `<bool>`) without calling `repr()` on the raw object
