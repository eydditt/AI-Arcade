"""Offline regression checks for provider usage normalization; never calls a model."""
from types import SimpleNamespace
from shared.meter import usage_of, safe_error_metadata

CASES = [
    ({"usage": {"prompt_tokens": 11, "completion_tokens": 7}}, (11, 7)),
    ({"usage": {"input_tokens": 13, "output_tokens": 5}}, (13, 5)),
    ({"usage_metadata": {"input_token_count": 17, "output_token_count": 3}}, (17, 3)),
    (SimpleNamespace(usage=SimpleNamespace(prompt_tokens=19, completion_tokens=2)), (19, 2)),
    (SimpleNamespace(usage=SimpleNamespace(input_tokens=23, output_tokens=1)), (23, 1)),
    ({"usage": {"prompt_tokens": None, "input_tokens": 29, "completion_tokens": None, "output_tokens": 4}}, (29, 4)),
    ({"usage": None}, (None, None)),
]

for payload, expected in CASES:
    actual = usage_of(payload)
    assert actual == expected, f"{payload!r}: expected {expected}, got {actual}"

print(f"PASS: {len(CASES)} offline provider-usage normalization cases")

class ProviderFailure(Exception):
    status_code = 429
    code = "rate_limit_exceeded"
    request_id = "req_test-123"

failure = ProviderFailure("This message must never be written to logs")
metadata = safe_error_metadata(failure)
assert metadata == {
    "error_type": "ProviderFailure",
    "provider_status_code": 429,
    "provider_error_code": "rate_limit_exceeded",
    "provider_request_id": "req_test-123",
}
assert "This message" not in repr(metadata)
print("PASS: sanitized provider diagnostics; exception text excluded")

# SDK/Pydantic usage containers seen in provider integrations.
class DumpUsage:
    def model_dump(self):
        return {"prompt_tokens": 31, "completion_tokens": 9}

class DictUsage:
    def to_dict(self):
        return {"input_tokens": 37, "output_tokens": 6}

assert usage_of(SimpleNamespace(usage=DumpUsage())) == (31, 9)
assert usage_of(SimpleNamespace(usage=DictUsage())) == (37, 6)
print("PASS: model_dump and to_dict provider usage objects")

# Never persist untrusted diagnostic strings that could contain sensitive text.
class UnsafeFailure(Exception):
    status_code = 500
    code = "x" * 81
    request_id = "request id with spaces"
unsafe = safe_error_metadata(UnsafeFailure("sensitive exception detail"))
assert unsafe == {"error_type": "UnsafeFailure", "provider_status_code": 500}
print("PASS: unsafe provider diagnostic values are omitted")
