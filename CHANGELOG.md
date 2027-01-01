# Changelog

## 2.4.0

- Smart Home was removed from the service, so `gn home` is gone with its subcommands. `gn home`
  (and `gn smarthome`) now only says "Feature Removed" and exits with status 1, without a login
  or a request. The `smarthome:read` and `smarthome:write` scopes and the `smartHome` permission
  are no longer offered by completion and `admin perms`.
- Any call the server answers with `feature_removed` (410) is reported as "Feature Removed"
  instead of "The server said no".
- `tests/test_removed.py` covers both.

## 2.3.3

- `gn me` with a service account's CLI token. Service accounts belong to machines and have a name
  instead of an email: it shows that name and the permission nodes the account holds, where it
  would have shown an empty email and the role "none". `--json` passes on the server's new
  `kind` and `displayName`. Nothing changes for other accounts or with older servers.
- `tests/test_info.py` covers both.

## 2.3.2

- Updated embedded Terms of Service (`TERMS.en.md`, effective 1 January 2027) to match the website's
  updated Terms (`@ganamaga.me` contact addresses and current service features). Because the
  embedded texts changed, existing `gn-cli` installations will prompt to re-accept them.
- Removed unaccepted contributor notices from `LICENSE` and `homebrew/LICENSE`.

## 2.3.1

- Terminated accounts. When an administrator has terminated the account, the server answers
  `account_terminated` (a login's error code, or a 403 on any other call). gn-cli now says
  "Account terminated" with what that means: the account can't sign in again, and its
  sessions, tokens and licences, gn-cli's to use the services with it included, are revoked.
  Before, it showed "Login failed (account_terminated)", "The server said no" or "your session
  has expired". A saved session of a terminated account is removed, as it can never work again.
- `tests/test_login.py` covers it: the login answer, the code steps' 403, and a saved session
  refused later.

## 2.3.0

- `auth login` works for accounts with two-factor authentication (an authenticator app).
  When the server answers `totp_required`, it asks for the code after the password; a
  recovery code works at the same prompt. A wrong code is asked again, up to the five
  tries a login attempt gets; a lockout, an expired attempt (5 minutes) or too many wrong
  codes end it with the reason (a lockout says until when). This step replaces the emailed
  new-device code. Before, such accounts got "Login failed (totp_required)".
- `--totp-code <code>` passes the code for scripts (`--password-stdin` logins). Without it,
  a non-interactive login to a 2FA account fails with a hint instead of hanging or guessing.
- Needs the backend's `POST /api/v2/auth/login/totp` (already deployed with 2FA itself).
- `tests/test_login.py`: login against a mock of the auth endpoints, run by CI on Linux.

## 2.2.1

- Attempt HTTP/3 (QUIC) on HTTPS requests when linked against a `libcurl` built with HTTP/3
  support (`CURL_VERSION_HTTP3`), falling back automatically to HTTP/2 or HTTP/1.1 when the
  server or network does not support QUIC, and log `HTTP/3` in `--debug` output.

## 2.2.0

- `rsys new-project` and `rsys edit-project` take `--unlisted`, next to `--public` and
  `--private`: the project's public URLs and CDN file links work for anyone who knows the slug,
  but it has no download page on the website. Needs a server with unlisted projects; an older
  one would have read the request as public, so gn-cli sends no `isPublic` with `--unlisted`,
  checks the answer, and fails (exit status 1) if the project didn't become unlisted. A
  `new-project` refused that way is left private.
- `rsys projects`, `rsys project` and the project summaries show public, unlisted or private.
- More than one of `--public`, `--unlisted` and `--private` is a usage error (exit status 2)
  before anything is sent; before, `new-project --public --private` made a public project.

## 2.1.0

- `gn character propose name=<name> [field=value...]`: in the AI sandbox, the model drafts a
  roleplay character and the user gets the same review card the chat's `propose_character`
  tool puts up (accept, edit, ask for changes, dismiss). It creates nothing on its own, and works
  only while the AI is answering in that chat (`--chat <id>` or `$GN_SANDBOX_CHAT`); otherwise
  the server answers 409. Fields: name (required), title, age, gender, appearance, personality,
  greeting, otherInfo; all sent as text.
- CLI token scope for it: `character:propose` (needs the backend's
  `/api/v2/ai/chats/{id}/character-proposals`).

## 2.0.0

Breaking: the Stock system is gone, on the server and here.

- `gn stock` and `gn stocks` are removed. They had only printed the sunset notice since
  the Stock system was shut down; now they are unknown commands (exit status 2, like any
  other). Scripts that checked for the `stock_sunset` error should drop those calls.
- `--period` and `--interval`, used only by the stock commands, are removed with them.
- The `stock:read` CLI token scope no longer exists. The server refuses to issue it, and a
  token created with it keeps its other scopes.

## 1.15.2

- The 1.15.1 changes, released: 1.15.1's ppc64le build hung on a stalled Ubuntu mirror and
  was never published. The cross builds now time out and retry a stalled apt download.

## 1.15.1

- `gn <command> --help` for logs, memory, web, tools/tool, chat, files, me and credits adds a
  Details block: every subcommand with its parameters and defaults, the shape of the output
  (field names), and examples that work as written. `gn logs --help` includes the `where`
  query language and says that a search looks back one hour unless told otherwise. Each page
  stays under 4,000 characters, so the AI sandbox shows it whole.

## 1.15.0

- `gn <command> --help` and `gn help <command>` show only that command's lines, its options and
  its section heading (`gn logs --help`: about 300 characters instead of the whole 15,000-character
  help). An unknown word, and `gn --help` alone, still print everything. In the AI sandbox, whose
  output is cut to a few thousand characters, the whole help used to lose its middle.
- The `logs` help points at `gn tools logs_search` for the parameters and the query language.

## 1.14.0

- `gn tools`, `gn tool <name> key=value…`: the AI's read-only tools from the terminal, the same
  ones a chat calls (needs the backend's `/api/v2/ai/tools`). `gn tools <name>` shows a tool's
  parameters, from the server.
- Short forms: `gn logs search|count|trace|sources|booru`, `gn memory list|read|read-chat`,
  `gn web search|fetch|research`. The memory commands run in a chat: `--chat <id>`, or
  `$GN_SANDBOX_CHAT` in the AI sandbox.
- CLI token scopes for them: `logs:read`, `memory:read`, `web:search`.

## 1.13.1

- Remove `gn khk`. KHK's membership applications moved off ganamaga.me to their own service
  with its own accounts, so its commands, the `khk:admin` token scope and the `khkAdmin`
  permission id reach nothing there any more.

## 1.13.0

- New builds: Linux armv7 (`gn-cli-linux-armv7`, 32-bit Raspberry Pi OS and other
  armhf systems), riscv64, ppc64le and s390x, cross-compiled and tested under QEMU.
- macOS is now one universal binary for Apple Silicon and Intel, published as both
  `gn-cli-macos-arm64` and `gn-cli-macos-x64`, and runs on macOS 11 and newer.
- Windows x86 (32-bit) build: `gn-cli-windows-x86.exe`.
- `gn-cli update` picks the right build on all of these; Homebrew installs on Intel Macs.
- Every platform builds on every push and pull request, macOS included.

## 1.12.1

- Build and publish Linux arm64 (`gn-cli-linux-arm64`) and Windows arm64
  (`gn-cli-windows-arm64.exe`) binaries on GitHub's native arm64 runners.
- `gn-cli update` picks the arm64 build on arm64 Linux and Windows.
- The Homebrew formula installs on arm64 Linux too.

## 1.11.2

- Move gn-cli into its standalone public repository.
- Build with a versioned local copy of the service terms, without a frontend checkout.
- Run CLI tests and the Linux, Windows and macOS release workflows from the repository root.
- License source and builds under MIT with the additional fork User-Agent condition.
- Allow configuring the HTTP User-Agent product at build time.
- Preserve rsys downloads, update filenames, compatibility selectors and the Homebrew tap.

Earlier release notes remain at https://ganamaga.me/releases/gn-cli.
