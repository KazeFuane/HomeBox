# HomeBox

Run a persistent Chromium browser on your home computer and reconnect through a simple dashboard. Your bookmarks, history and ordinary cookies live in a Docker volume, so closing the viewer does not erase your browser profile.

HomeBox runs its own Linux browser inside Docker. It does not share your Windows desktop or existing Chrome profile. Everyone who signs in controls the same HomeBox browser.

**Version: 0.3.2.** See [CHANGELOG.md](CHANGELOG.md) for changes and live tests still pending.

## 1. Download HomeBox

On this GitHub page, click **Code → Download ZIP** and extract the whole ZIP into a private folder outside OneDrive or shared folders. Do not run the launchers from inside the ZIP.

If you use Git instead:

```sh
git clone https://github.com/KazeFuane/HomeBox.git
cd HomeBox
```

Already using HomeBox or HomeTab? Read [Upgrading](#upgrading) first.

## 2. Start locally

### Windows

You need internet access for the first download and Docker Desktop using Linux containers. Docker setup may require hardware virtualization, WSL, administrator permission or a restart.

1. Double-click **Start.cmd** in the extracted folder.
2. If Docker Desktop is missing, the launcher offers to install it. Follow the Windows and Docker prompts. If asked to restart, save your work, restart, then reopen **Start.cmd**.
3. Wait for Docker to start and HomeBox to download/build its services. The first launch can take several minutes.
4. When checks pass, the launcher prints your private password and opens **http://127.0.0.1:8787/**.
5. Sign in with that password, then select **Open browser**. Close the launcher window after signing in.

If automatic installation is unavailable, install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/), complete its setup, then run **Start.cmd** again. Keep Docker's unauthenticated TCP port 2375 option off.

### macOS or Linux

Install Docker with Compose v2 and OpenSSL. Start the Docker engine, open a terminal in the HomeBox folder, and run:

```sh
sh start.sh
```

The script creates your passwords, starts the services, checks the viewer and prints the dashboard password. Open **http://127.0.0.1:8787/**, sign in, then select **Open browser**.

Python and Node.js are not needed on your computer just to run HomeBox: the application runs in Docker.

### Check the result

Open a harmless page in the inner Chromium browser and bookmark it. Close the viewer tab, reopen it from the dashboard, and check that the bookmark remains. Check keyboard and mouse input too.

The `127.0.0.1` address works only on the computer running HomeBox. For another computer or network, use the optional remote setup below.

## 3. Passwords and the private .env file

**There is no shared default password. You do not need to create `.env` yourself.** On first launch, **Start.cmd** or **start.sh** creates `.env` beside `compose.yaml` with two randomly generated passwords. Later launches reuse it.

| Setting | What it does |
| --- | --- |
| `HOMETAB_PASSWORD` | Your HomeBox dashboard sign-in password. The older internal name is intentional. |
| `VIEWER_PASSWORD` | A separate password used internally between the gateway and Chromium viewer. You normally never enter it. |

To find your sign-in password again, rerun the launcher or open your local `.env` and read the value after `HOMETAB_PASSWORD=`.

The repository includes a blank [`.env.example`](.env.example) explaining these settings. **For normal setup, leave it as an example and let the launcher generate `.env`.** For manual setup, copy `.env.example` to `.env`, then fill BOTH values with different, strong, randomly generated passwords before starting Docker Compose. Do not save it as `.env.txt` or leave values blank.

Your `.env`, token files and private keys are excluded by `.gitignore`. Never upload them, paste them into issues, or share screenshots containing passwords. Each new installation creates its own credentials; nobody needs the original author's `.env`.

To replace lost or compromised passwords, stop local and remote services first. Move the old `.env` to a private backup outside the project, then rerun the launcher. Reconfigure any optional remote settings afterwards. This does not delete the Chromium profile.

## 4. Optional: connect from another network

Start with a working local setup. The Windows remote launcher uses Tailscale Funnel and a phone authenticator. Your home computer must stay awake, online and running Docker.

1. Have a personal Tailscale account and phone authenticator app ready.
2. Run **Remote.cmd** on the home Windows computer and accept its remote-access prompt.
3. Follow the Tailscale sign-in link and authorize your HomeBox device.
4. Add the private setup key to your authenticator app, then enter its six-digit code in the launcher.
5. Approve the Funnel request if prompted. Wait for your actual HTTPS address and **HTTPS verified**.
6. Open that exact address on the other computer. Enter your HomeBox password and a fresh authenticator code, then select **Open browser**.

The other computer needs only a browser. Remote setup makes the sign-in page publicly reachable; the viewer requires your password and authenticator code. A signed-in user can control the shared browser and its signed-in accounts.

Read [REMOTE.md](REMOTE.md) for the full walkthrough, connection checks, authenticator recovery and shutdown. Run **Remote-Off.cmd** to turn off Funnel while leaving the local browser running. Starting **Start.cmd** alone does not turn off previously enabled remote access.

For existing Cloudflare domain owners, [CLOUDFLARE.md](CLOUDFLARE.md) describes an alternative. Use one remote method at a time.

## Everyday use

| Task | Action |
| --- | --- |
| Open the local dashboard | Visit `http://127.0.0.1:8787/` while HomeBox is running. |
| Disconnect without stopping Chromium | Close the viewer tab. |
| Sign out of this device | Choose **Sign out** in the dashboard's S menu. Its viewer tabs disconnect. Other signed-in devices have independent sessions. |
| Start or resume on Windows | Run **Start.cmd**, or **Remote.cmd** for remote access. |
| Stop on Windows | Run **Stop.cmd**. It attempts to stop local and configured remote services and retains your data. |
| Stop local-only macOS/Linux | Run `docker compose stop` from the project folder. Stop separately configured tunnels using their guide. |
| Check the Windows setup | Run **Check.cmd**. |
| Check the remote address | Run **Remote-Check.cmd**. |

Save unsent work before stopping. Dashboard sessions last up to 12 hours and may end sooner after a gateway restart or remote identity expiration. Signing in again reconnects to the browser.

### Where your data lives

Chromium's profile is stored in the Docker volume **`hometab_profile`**, not in GitHub or the project folder. The `hometab` name is retained for compatibility.

Keep that volume and back it up before upgrading. **Do not run `docker compose down -v` or delete the volume unless you intend to erase the browser data.** Copying the project folder alone does not back up the profile. Restoring tabs is best effort, and websites decide when their own logins expire.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| Docker runs but setup waits at step 2 | Close earlier waiting launchers. Run **Check.cmd**, confirm Linux containers mode, then reopen **Start.cmd**. This version checks both `desktop-linux` and `default` local connections. |
| Exit code 6 or missing Virtual Machine Platform | Rerun the launcher and follow its Windows feature/WSL prompts. Save your work, restart if requested, then rerun it. Administrator permission may be needed. |
| Dashboard does not open | Run **Check.cmd**, check that port 8787 is free, and use `http://127.0.0.1:8787/` on the home computer. |
| Viewer offline | Allow time for Chromium to start, refresh the dashboard, then run **Check.cmd** again. |
| Password rejected | Use `HOMETAB_PASSWORD` without extra spaces. Allow cookies. After six failed attempts, wait one minute. |
| Incomplete .env | Both passwords are required. Stop services, privately back up the file outside the project, then rerun the launcher to generate a complete file. |
| Remote URL or authenticator fails | See [remote troubleshooting](REMOTE.md#if-anything-fails). Use automatic date/time and wait for a fresh code. |
| Slow stream or black screen | Test on the home computer first. Try a smaller viewer window or lower frame rate in its sidebar. Check browser and WebSocket support. |

If Virtual Machine Platform still needs manual enabling, open PowerShell **as administrator**, run this command, restart Windows, then reopen the launcher:

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
```

For terminal diagnostics in the project folder:

```sh
docker compose ps
docker compose exec -T gateway python check.py
docker compose logs --tail 60 browser gateway
```

Review logs locally and remove secrets before sharing them. Readiness checks confirm HTTP responses; verify video, keyboard and mouse separately in the viewer.

## Upgrading

1. Stop the old installation and its remote services.
2. Back up the old folder and Docker profile volume.
3. Extract the new version into a separate folder. Do not run both versions at once.
4. From HomeBox 0.2 or later, privately copy your existing `.env` into the new folder if you want to keep the passwords. From HomeTab 0.1, let the launcher generate new credentials instead.
5. Start the new version using the same Docker engine to reuse `hometab_profile`. Reconfigure remote access if needed.

To refresh container images for the current source version after backing up and stopping services:

```sh
docker compose pull browser
docker compose build --pull gateway
```

Then rerun the appropriate launcher. Chromium currently tracks the upstream `latest` image; review upstream changes before updating. HomeTab 0.1's old port 3443 is replaced by 8787.

## Project files and development

| File or folder | Purpose |
| --- | --- |
| `gateway/` | Python gateway, sign-in/session handling, readiness checks and dashboard assets. |
| `compose.yaml` | Local Chromium and gateway services. |
| `compose.funnel.yaml` | Optional Tailscale services. |
| `compose.remote.yaml` | Optional Cloudflare services. |
| `Start.cmd`, `start.sh` | Local launchers and first-run password generation. |
| `Remote*.cmd`, `REMOTE.md` | Windows remote setup, checks and shutdown. |
| `tests/` | Python tests with a simulated viewer and dashboard logic checks. |

For development, use Python 3.12 in a virtual environment:

```sh
python -m venv .venv
```

Activate it on Windows PowerShell with `.\.venv\Scripts\Activate.ps1`, or on macOS/Linux with `. .venv/bin/activate`. Then:

```sh
python -m pip install -r gateway/requirements.txt
python -m unittest discover -s tests -v
```

With Node.js 20 or later, run:

```sh
node tests/dashboard.cjs
```

These tests do not replace a live Docker check. Verify streaming, input, sign-out with an open viewer, and bookmark persistence after stopping/restarting. See [CHANGELOG.md](CHANGELOG.md) for existing verification limits.

## Privacy

Use a trusted personal computer. The local dashboard binds only to `127.0.0.1`; do not publish that port or forward router ports. Docker administrators can read secrets and the browser profile. Clipboard sync, file transfers and device forwarding are disabled by default. Dashboard activity stays in memory and does not record visited URLs, but Chromium still has its own history.
