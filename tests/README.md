# RSYS CLI tests

The suite runs a binary against a disposable local HTTP server. It uses fake tokens,
temporary config/download directories, and no production services. It checks exact
matching, manifests and shared files, early validation, interrupted uploads, schema
pinning, stale writes, private downloads, checksums, multipart bytes, and old general
publishing behavior. The Linux leg of `gn-cli.yml` runs it against the full executable:

```sh
python3 tests/test_rsys.py --binary build/gn-cli -v
```

`test_info.py` covers `gn me` for a person and for a service account.
`test_removed.py` covers removed features: `gn home`, and a server answering `feature_removed`.

`test_login.py` covers `auth login` the same way, against a mock of the auth endpoints:
password logins, and accounts with an authenticator app, both with `--totp-code` and
typed at the prompt (through a pseudo-terminal, so it skips that part on Windows):

```sh
python3 tests/test_login.py --binary build/gn-cli -v
```

For focused Linux development with a C++20 compiler, libcurl development files and
nlohmann/json headers installed:

```sh
python3 tests/build_rsys_driver.py --build-dir /tmp/rsys-cli-tests
python3 tests/test_rsys.py --binary /tmp/rsys-cli-tests/gn-cli-rsys-test -v
```

If JSON headers are in another directory, add `--json-include /path/to/include`.
The focused entry point includes the production parser and links the production
RSYS handlers and transport. Function-section linking discards unrelated entry
points and commands. It does not package the application or embed its notices.
Use the normal build workflow for platform packaging and distribution checks.

After deployment, check a public project without credentials or writes. Supply its
exact selectors (and `--prerelease` for prerelease-only projects):

```sh
python3 tests/check_rsys_rollout.py --project gn-cli --compat os=linux --compat architecture=x64
```

The parallel gn-cli publisher generates its complete platform manifest with
`scripts/rsys_variants.py` in the final publish job. Its mapping checks run with:

```sh
python3 tests/test_publish_manifest.py -v
```
