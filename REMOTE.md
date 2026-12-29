# HomeBox from a second laptop

You can use a normal browser on a different network. The Windows PC at home runs Docker Desktop, Chromium and the connector. The second laptop needs no HomeBox installation, Tailscale app or browser extension. A phone authenticator provides a fresh sign-in code. The home PC must stay awake and online with Docker running.

**Privacy** — Remote.cmd makes a sign-in page reachable from the public internet at an HTTPS address supplied by Tailscale. Anyone can reach that page. The viewer requires your private HomeBox password and a code from your authenticator. Use only on personal devices and networks or where you have permission. Keep the profile private. A signed-in user controls the shared Chromium session, including any accounts open in it. The certificate hostname can appear in public certificate logs.

## First time on the home PC

1. Extract the entire ZIP into a new private folder. If you have used HomeBox before, stop the old version and read the upgrade notes in README.md. Have your authenticator app ready. You will need a personal Tailscale account. A domain purchase is unnecessary.
2. Double-click **Remote.cmd**. Review the prompt and press Y to proceed. It runs the local setup first, including Docker Desktop startup. If installation requires a reboot, run Remote.cmd again afterwards.
3. If the launcher prints a Tailscale sign-in link, open it on your home PC. Sign in to your personal account and authorize the dedicated HomeBox device. Leave the launcher open. Check any device approval requests in Tailscale.
4. On your phone, choose the authenticator's option to add a time-based account by entering a setup key. Name it HomeBox. Enter the private key printed by the launcher. Type the six digits from your phone back into the launcher and press Enter. Keep the setup key secret. Do not photograph or share the window.
5. Review and approve the Funnel request in Tailscale if prompted. This can enable HTTPS, MagicDNS and permission to publish services for your Tailscale network. Use an account you control and review the policy before approving.
6. The launcher prints **Your laptop address**. It reads the device name from Tailscale. Use that exact HTTPS address. Wait for **HTTPS verified**. If DNS is still pending, wait up to ten minutes and run **Remote-Check.cmd**. Keep the password printed at the end in your password manager. Close the window.

## On the second laptop

Open the verified HTTPS address in a private browser window. Check the address and certificate. You should see two fields. Enter your HomeBox password and a **fresh** six-digit code. Select **Sign in**, then **Open browser**. To test continuity, leave a harmless page open at home and confirm the laptop shows the same tab. Close the viewer and sign out from the dashboard when finished. Reopening the viewer on another device can change its resolution or reconnect the stream.

The password is generated on the home PC. It is different from your Tailscale password. Each code is accepted once. Wait for a new one after enrollment. The HomeBox login lasts up to 12 hours. Signing in again reconnects to your existing browser. HomeBox never needs your Tailscale account password.

## Stop and reconnect

- **Remote-Check.cmd** displays the assigned URL and tests the public login page without sending a password. It does not start a new connection. Test the actual stream separately on the other laptop.
- **Remote-Off.cmd** stops the remote gateway, clears the dedicated node's Funnel configuration and stops the connector. The local browser stays open. Confirm the login page is unreachable from another network. To reconnect, run Remote.cmd again.
- **Stop.cmd** stops the remote and local services. It retains the profile. Starting only Start.cmd does not switch off previously enabled services.
- The connector and gateway can resume when Docker restarts if you left them enabled. To retire the connection, run Remote-Off.cmd and remove the dedicated device from your Tailscale account. Protect the Docker volumes and .env file. Docker administrators can read the secrets.
- The older Cloudflare option remains in CLOUDFLARE.md for existing domain owners. Choose one remote method at a time. If you enabled Cloudflare previously, stop it using its own instructions before switching. Remote-Off.cmd controls only Funnel.

## If anything fails

- **Only one password field or a certificate warning** — Stop. Do not sign in. Confirm the address on the home PC with Remote-Check.cmd. If it cannot be verified, run Remote-Off.cmd.
- **Sign-in link expired or device not authorized** — Run Remote.cmd on the home PC again and complete Tailscale sign-in. Approve only your own HomeBox device. Device key expiry or policy changes can require reauthorization.
- **DNS pending, timeout or 502** — Leave the PC awake, allow up to ten minutes for DNS, and use Remote-Check.cmd. Check the local viewer with Check.cmd. Check that the dedicated device is connected and your account permits Funnel, MagicDNS and HTTPS. A timeout means HomeBox has not confirmed the public page. Do not enter credentials until the address is verified. Do not open router ports or disable a firewall.
- **Code rejected** — Use automatic date and time on both devices. Wait for the next code. Six failed attempts cause a one-minute cooldown. If you lose your authenticator, stop remote access before resetting it as described below.
- **Poor streaming** — Funnel is a beta service with bandwidth limits. Try a smaller viewer window or a lower frame rate in the viewer sidebar. If a managed network disallows remote browsing, stop and ask its administrator.
- **Unexpected exit** — Closing the command window during setup can leave services running. Use Remote-Off.cmd and check the away and link services in Docker Desktop.

## Replacing a lost authenticator

Only on the trusted home PC, first run Remote-Off.cmd and confirm the remote services are stopped. From a terminal in the extracted HomeBox folder run the following commands. They clear only HomeBox authenticator pairing. The old authenticator will no longer work. Run Remote.cmd again and enroll your own phone.

```powershell
docker --context default compose -f compose.yaml -f compose.funnel.yaml build away
docker --context default compose -f compose.yaml -f compose.funnel.yaml run --rm --no-deps -T enrollment python pairing.py reset
```

## References

- [Tailscale Funnel and its limitations](https://tailscale.com/docs/features/tailscale-funnel)
- [Personal plan eligibility](https://tailscale.com/pricing)
- [Funnel command reference](https://tailscale.com/docs/reference/tailscale-cli/funnel)
