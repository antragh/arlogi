# Spec Delta: json-handlers-and-rotation

## ADDED Requirements

### Requirement: Reservation of underscore-prefixed record attributes in JSON output

Record attributes whose keys start with `"_"` SHALL be reserved for internal record attributes (such as `_arlogi_attribution` injected by `TraceLogger` caller attribution) and MUST be excluded entirely from JSON output by `JSONFormatter` and `SyslogJSONFormatter`, appearing neither at the top level nor inside the nested `"extra"` collision object.

#### Scenario: Underscore-prefixed record attributes are reserved and excluded

- **WHEN** a record carries attributes whose keys start with `"_"` (such as an `extra={"_request_id": "req-42"}` attribute alongside the internal `_arlogi_attribution`) and is formatted by `JSONFormatter` or `SyslogJSONFormatter`
- **THEN** no key starting with `"_"` appears at the top level or inside the nested `"extra"` object of the emitted JSON
