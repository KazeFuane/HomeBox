# HomeBox 0.3.2

Windows launchers check desktop-linux and default through local Windows named pipes. Each Docker CLI probe has a timeout. Check.cmd shows connection diagnostics even before initial setup. The system-wide Docker context stays unchanged. The Windows launcher has been statically checked only.

# HomeBox 0.3.1

The launcher checks Virtual Machine Platform and WSL before a fresh Docker Desktop installation. It requests permission before making changes. It returns control to the user for any restart, recognizes signed WinGet errors and reports the matching launcher to reopen. Existing Docker Desktop installations keep the normal startup path. Windows execution still requires testing on the home PC.

# HomeBox 0.3

Adds opt-in remote access through Tailscale Funnel, authenticator pairing, a login check and separate remote shutdown. The older Cloudflare option remains available for existing installations.

# HomeBox 0.2.1

Windows setup now starts Docker Desktop, offers an interactive install if missing, waits for Linux containers, checks the local dashboard and opens it. It uses the standard local Docker endpoint. Two additional tests verify startup checks against a simulated viewer with authentication enabled and disabled. Windows execution and live Docker streaming still need verification on a Windows PC.

# HomeBox 0.2

- Retains the original HomeTab Docker volume and adds an authenticated dashboard, live viewer checks, response times and recent session events.
- Adds a fixed-destination HTTP and WebSocket gateway. The browser has no host port. The gateway runs as a non-root user with a read-only filesystem and no Docker socket.
- Separates viewer and dashboard passwords, limits sign-in attempts and disconnects streams at sign-out or expiry.
- Adds desktop hardening, a 30 fps starting target, Windows launch and diagnostics, a shell launcher and optional identity-gated remote access.

## Verification

Seven local tests exercise access controls, session expiry, viewer failure and recovery, remote identity checks and binary and text WebSocket relay with a simulated viewer. A separate Node test checks dashboard and preview callbacks with a simulated document. The shell launcher's password generation and reuse were checked with a Docker stub.

Pending live checks include Docker builds, the Windows launcher, Chromium video and input, profile reuse after restart, responsive rendering in a real browser and an authorized remote connection. This release has not been deployed.

## Roadmap

1. Run the complete flow on Windows Docker Desktop and Linux, verify restore after a host restart, then pin the tested image digests.
2. Add guided encrypted profile backup and restore with a recovery test.
3. Measure end-to-end streaming delay on approved networks and add quality presets based on results.
