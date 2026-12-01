# CI failure: encode/httpx

Run: [Test Suite #46307152808](https://github.com/encode/httpx/actions/runs/46307152808) — **failure**
Event: `pull_request` on `fix-invalid-port-range` (`c7086b80fd`)
Started: Nov 29, 2026 UTC. Facts fetched Dec 1, 2026 UTC.
Display title (from GitHub): Raise InvalidURL for out-of-range ports

This report classifies the first failed job/step. It does not rerun CI, comment, or push a fix.

## Classification: `test`
The failing step name or log shows a test runner.

## First failed job
- Job: **Python 3.14** — failure — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006853
- First failed or timed-out step: **Run tests** (failure)
- Cancelled jobs (likely cascade): Python 3.10, Python 3.11, Python 3.12, Python 3.13.

## Error excerpt
```
=================================== FAILURES ===================================
_______________________ test_httpcore_exception_mapping ________________________

server = <tests.conftest.TestServer object at 0x7b751e5fc980>

    def test_httpcore_exception_mapping(server: TestServer) -> None:
        """
        HTTPCore exception mapping works as expected.
        """
        impossible_port = 123456
        with pytest.raises(httpx.ConnectError):
>           httpx.get(server.url.copy_with(port=impossible_port))
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_exceptions.py:45: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
httpx/_urls.py:340: in copy_with
    return URL(self, **kwargs)
           ^^^^^^^^^^^^^^^^^^^
httpx/_urls.py:119: in __init__
    self._uri_reference = url._uri_reference.copy_with(**kwargs)
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
httpx/_urlparse.py:198: in copy_with
    return urlparse("", **defaults)
           ^^^^^^^^^^^^^^^^^^^^^^^^
httpx/_urlparse.py:321: in urlparse
    parsed_port: int | None = normalize_port(port, scheme)
                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

port = '123456', scheme = 'http'

    def normalize_port(port: str | int | None, scheme: str) -> int | None:
        # From https://tools.ietf.org/html/rfc3986#section-3.2.3
        #
        # "A scheme may define a default port.  For example, the "http" scheme
        # defines a default port of "80", corresponding to its reserved TCP
        # port number.  The type of port designated by the port number (e.g.,
        # TCP, UDP, SCTP) is defined by the URI scheme.  URI producers and
        # normalizers should omit the port component and its ":" delimiter if
        # port is empty or if its value would be the same as that of the
        # scheme's default."
        if port is None or port == "":
            return None
    
        try:
            port_as_int = int(port)
        except ValueError:
            raise InvalidURL(f"Invalid port: {port!r}")
    
        if port_as_int < 0 or port_as_int > 65535:
>           raise InvalidURL(f"Invalid port: {port!r}")
E           httpx.InvalidURL: Invalid port: '123456'

httpx/_urlparse.py:414: InvalidURL
=========================== short test summary info ============================
SKIPPED [1] tests/client/test_auth.py:273: netrc files without a password are valid from Python >= 3.11
================== 1 failed, 1419 passed, 1 skipped in 4.48s ===================
##[error]Process completed with exit code 1.
```

Annotations on the failed job:
- (warning) Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/checkout@v4. For more information see: https://github.blog/changelog/2025-09-19-deprecation-of-node-20-on-github-actions-runners/
- (failure) Process completed with exit code 1.

## Next action (draft only)
- Open the failing test output (see excerpt). The test-triage skill on this same run will list named tests.
- Do not call this a flake unless you have mixed results for the same job on the same commit.

