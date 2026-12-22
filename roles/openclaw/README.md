# openclaw

Standalone OpenClaw release behind oauth2-proxy and Keycloak SSO

Inputs: see `meta/argument_specs.yml` (or `ansible-doc -t role -r roles openclaw`). Defaults: `defaults/main.yml`.

Requires the preflight role (cluster domain, secrets) and a Keycloak realm with the `openclaw-proxy`
client. Keycloak only accepts redirects to `openclaw-<user>-<namespace>`, so the release name keeps that shape.
