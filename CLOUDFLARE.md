# Optional browser-only access

**Off by default.** Use only when you have permission to access a personal remote browser from the device and network. Follow workplace rules. If access is blocked or unapproved, leave this off.

This option uses Cloudflare Access and a named Cloudflare Tunnel on your home PC. It requires a domain you manage, Cloudflare Zero Trust and an identity provider. Costs depend on your domain and account. The client uses a modern browser without an extension or VPN. Cloudflare terminates HTTPS and handles the stream. Enable this only if you accept that trust model.

The default gateway is for local use only. A second gateway validates the signed identity assertion on every remote request, including the WebSocket handshake. It checks issuer, application audience, expiration, application token type and the one permitted email. A separate HomeBox password is still required. The two gateways have separate sign-ins and activity logs. Both reach the same Chromium profile.

## Before connecting a tunnel

1. Complete the local setup and acceptance test. Verify the home PC is trusted, patched and stays awake. You control every site signed in on that profile.
2. In Cloudflare Zero Trust, create a [self-hosted Access application](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) for a dedicated hostname such as desk.example.org. Protect the entire hostname including all paths. Allow only your exact identity and require MFA at the identity provider. Do not use Bypass or a public fallback. Check that the policy rejects other users. Use a short session duration.
3. Find the team name from your team domain and the [application AUD tag](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/). Append the four lines below to the existing private .env file, replacing each example. Keep both generated password lines unchanged.

```dotenv
PUBLIC_HOST=desk.example.org
ACCESS_TEAM=your-team
ACCESS_AUD=replace-with-your-application-audience
ACCESS_EMAIL=you@example.org
```

Use only the team prefix from your-team.cloudflareaccess.com. Do not put a scheme or path in PUBLIC_HOST.

## Enable only after approval

1. Create a dedicated, remotely managed [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/). Route the exact Access-protected hostname to `http://remote:8080`. Preserve the public Host header. Never point it at gateway, the loopback dashboard, or the browser container. Leave WebSockets enabled. Disable caching for this hostname.
2. Save only the tunnel token as plain text in a file named `tunnel.token` next to compose.yaml. The file must be readable by cloudflared in the container. Keep the parent directory private. Never commit or send it. Do not use a quick tunnel.
3. In the HomeBox folder run the following command. This is the step that connects the tunnel.

```sh
docker compose -f compose.yaml -f compose.remote.yaml up -d --build
```

4. From an authorized browser, open the HTTPS hostname in a private window. You should see the identity login first. Verify a denied identity cannot reach HomeBox. Then sign in with your approved identity and HomeBox password. Confirm the dashboard says Cloudflare Access, launch Chromium, and verify video and input. Test sign-out while a viewer is open. If the identity gate is missing, stop the tunnel immediately.
5. Close all viewer tabs and sign out when finished. Access token expiration closes the stream. Revoking a policy may not terminate an already open connection immediately. Stop the remote services for immediate shutdown.

## Disable remote access

```sh
docker compose -f compose.yaml -f compose.remote.yaml stop tunnel remote
```

Confirm both are stopped in Docker Desktop. Remove the public hostname route, then revoke the tunnel token if retiring the setup. Keep Access protection until the route is gone. Starting the local launcher alone does not disable an existing tunnel. Never forward router ports.
