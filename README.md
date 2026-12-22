# agent-marketplace-playbook

Ansible playbooks that deploy [agent-marketplace](../agent-marketplace) to OpenShift: Keycloak, S2I
builds of the backend and frontend, the marketplace itself, a standalone OpenClaw instance, and an
opt-in Kata Containers runtime. Everything runs on the controller against the **current `oc login`
context**. There's no inventory of remote hosts.

```
src/agent-marketplace/      app source: backend/ (FastAPI BFF) and frontend/ (React SPA)
helm/                       charts owned by this repo
  openclaw/                 OpenClaw + oauth2-proxy + nginx (official image, MLflow off)
  keycloak/                 self-contained Keycloak + Postgres, agent-marketplace realm
  agent-marketplace/        marketplace frontend + backend umbrella chart
openshift/                  backend/frontend BuildConfig templates (S2I, binary source)
roles/
  preflight                 CLI + login checks, cluster domain, route hosts, generated secrets
  keycloak                  project + Keycloak release
  marketplace_images        S2I-builds backend/frontend from the agent-marketplace checkout
  marketplace               openclaw-chart ConfigMap (what the backend auto-deploys) + marketplace release
  kata                      c5n.metal MachineSet, Sandboxed Containers Operator, KataConfig   (opt-in)
  openclaw                  one standalone OpenClaw release
playbooks/
  site.yml                  preflight -> [kata] -> keycloak -> marketplace_images -> marketplace
  openclaw.yml              preflight -> [kata] -> keycloak -> openclaw
  kata.yml                  preflight -> kata
```

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/ansible-galaxy collection install -r requirements.yml
source .venv/bin/activate

oc login ...                                   # the playbooks never log in themselves
ansible-playbook playbooks/site.yml            # full marketplace
ansible-playbook playbooks/site.yml -e marketplace_images_rebuild=true   # rebuild images after code changes
```

The backend and frontend images are built from `src/agent-marketplace` in this repo
(`agent_marketplace_src_dir`). Images that already exist are not rebuilt unless
`marketplace_images_rebuild=true`.

Standalone OpenClaw (reuses or deploys the same Keycloak; the user must exist in the realm):

```bash
ansible-playbook playbooks/openclaw.yml \
  -e openclaw_llm_api_base=https://<endpoint>/v1 -e openclaw_llm_api_key=<key> \
  -e '{"openclaw_llm_models": [{"id": "<model>", "name": "<model>", "api": "openai-completions"}]}' \
  -e openclaw_user=bob
```

## Kata (disabled by default)

`kata_enabled: false` in `inventories/local/group_vars/all.yml`. With `-e kata_enabled=true`, `site.yml`
and `openclaw.yml` first provision a `c5n.metal` MachineSet (cloned from the first worker MachineSet),
install the Sandboxed Containers Operator, and wait for the `kata` RuntimeClass. Then they run every
OpenClaw pod with `runtimeClassName: kata`: the standalone release, plus every agent the marketplace
auto-deploys, through the packaged chart's default. The bare-metal node takes 15-20 min to boot and is
billed until the MachineSet is scaled to 0.

## Key variables

| Variable | Default | Where |
|---|---|---|
| `marketplace_project` / `marketplace_release` | `agent-marketplace` | group_vars |
| `agent_marketplace_src_dir` | `<repo>/src/agent-marketplace` | group_vars |
| `kata_enabled` | `false` | group_vars |
| `openclaw_user` | `alice` (release `openclaw-<user>`, namespace `agents`) | group_vars / role default |
| `openclaw_llm_api_base`, `openclaw_llm_api_key`, `openclaw_llm_models` | **required** for `openclaw.yml` | `-e` |
| `marketplace_images_rebuild` | `false` | role default |
| `kata_instance_type`, `kata_volume_size` | `c5n.metal`, `500` | role default |

Every role documents its inputs in `meta/argument_specs.yml` (`ansible-doc -t role -r roles <role>`).

## Design notes

- **Secrets** are generated on the first run into `.secrets/<cluster-domain>/` (gitignored) and reused
  after that. Never delete them while the cluster lives: Keycloak imports its realm with
  `IGNORE_EXISTING`, so regenerated client secrets would silently stop matching. Back them up.
- **MLflow is off**: no tracing proxy, and agents use the chart's official OpenClaw image instead of a
  custom MLflow build (`backend.env.openclawImage: ""`).
- **Official OpenClaw image** is pinned to the last digest verified under the restricted SCC. Newer
  upstream builds need the chmod/HOME patches that only the `dichn/openclaw` fork's image carries.
- **Route hosts are pinned** (`<release>-backend-<project>.apps.<domain>`, ...) because the frontend
  bakes the backend URL in at build time.
- **openclaw-chart ConfigMap** is only re-applied when the chart sources change (checksum annotation),
  and then the backend is restarted, because it extracts the chart in an init container.
- **Standalone release names** must be `openclaw-<user>`: the realm's `openclaw-proxy` client only
  allows redirects to `https://openclaw-<user>-agents.apps.<domain>/oauth2/callback`.

## Development

```bash
yamllint . && ansible-lint          # production profile, must pass
helm lint helm/*
```
