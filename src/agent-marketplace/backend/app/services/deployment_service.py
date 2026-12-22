"""Deploys, lists, and manages the lifecycle of agent instances.

Supports the two deployment engines called out in PRD section 2.3:
Helm charts (shells out to the `helm` CLI) and plain Kubernetes Deployment
manifests (via the Kubernetes Python client). Every managed resource carries
the `agent.marketplace/managed=true` label (configurable) so deployments can
be discovered purely via label selectors — no separate database required.
"""
import json as json_stdlib
import os
import secrets
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml
from fastapi import HTTPException, status
from kubernetes.client import (
    V1Container,
    V1ContainerPort,
    V1Deployment,
    V1DeploymentSpec,
    V1EnvVar,
    V1LabelSelector,
    V1ObjectMeta,
    V1PodSpec,
    V1PodTemplateSpec,
    V1Service,
    V1ServicePort,
    V1ServiceSpec,
)
from kubernetes.client.exceptions import ApiException

from app.config import Settings
from app.k8s.client import ROUTE_GROUP, ROUTE_VERSION, K8sClients
from app.models.agent import AgentCatalogEntry
from app.models.deployment import CreateDeploymentRequest, DeploymentStatus, DeploymentSummary
from app.services import llm_config_service

OWNER_LABEL = "agent.marketplace/owner"
AGENT_ID_LABEL = "agent.marketplace/agent-id"
DEPLOYMENT_NAME_LABEL = "agent.marketplace/deployment-name"
# Annotation (not a label) because catalog display names can contain spaces
# ("CrewAI Research Assistant"), which K8s label values don't allow.
AGENT_DISPLAY_NAME_ANNOTATION = "agent.marketplace/agent-display-name"


def _managed_labels(settings: Settings) -> dict[str, str]:
    return {settings.k8s_managed_label_key: settings.k8s_managed_label_value}


def _deployment_name(agent: AgentCatalogEntry, requested_name: str | None) -> str:
    if requested_name:
        return requested_name
    return agent.id


def _validate_required_env(agent: AgentCatalogEntry, env: dict[str, str]) -> None:
    missing = [key for key in agent.env.required if key not in env or not env[key]]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required environment variable(s): {', '.join(missing)}",
        )


# --- Status derivation --------------------------------------------------------

def _derive_status(deployment) -> DeploymentStatus:
    spec_replicas = deployment.spec.replicas or 0
    status_obj = deployment.status
    ready_replicas = status_obj.ready_replicas or 0

    if spec_replicas == 0:
        return DeploymentStatus.STOPPED

    for condition in status_obj.conditions or []:
        if condition.type == "ReplicaFailure" and condition.status == "True":
            return DeploymentStatus.ERROR

    if ready_replicas >= spec_replicas and spec_replicas > 0:
        return DeploymentStatus.RUNNING
    if ready_replicas == 0:
        return DeploymentStatus.PENDING
    return DeploymentStatus.RUNNING


def _route_url(clients: K8sClients, settings: Settings, namespace: str, name: str) -> str | None:
    if not clients.supports_routes:
        return None
    try:
        route = clients.custom_objects.get_namespaced_custom_object(
            group=ROUTE_GROUP, version=ROUTE_VERSION, namespace=namespace, plural="routes", name=name,
        )
        host = route.get("spec", {}).get("host")
        if not host:
            return None
        tls = route.get("spec", {}).get("tls")
        scheme = "https" if tls else "http"
        return f"{scheme}://{host}"
    except ApiException as exc:
        if exc.status == 404:
            return None
        return None


# --- K8s-manifest deployment engine -------------------------------------------

def _build_k8s_manifests(
    settings: Settings, agent: AgentCatalogEntry, name: str, namespace: str, owner: str, env: dict[str, str],
):
    labels = {
        **_managed_labels(settings),
        AGENT_ID_LABEL: agent.id,
        DEPLOYMENT_NAME_LABEL: name,
        OWNER_LABEL: owner,
    }
    port = agent.deployment.port

    container = V1Container(
        name="agent",
        image=agent.deployment.image,
        ports=[V1ContainerPort(container_port=port)],
        env=[V1EnvVar(name=k, value=v) for k, v in env.items()],
    )
    deployment = V1Deployment(
        metadata=V1ObjectMeta(
            name=name,
            namespace=namespace,
            labels=labels,
            annotations={AGENT_DISPLAY_NAME_ANNOTATION: agent.display_name},
        ),
        spec=V1DeploymentSpec(
            replicas=1,
            selector=V1LabelSelector(match_labels={DEPLOYMENT_NAME_LABEL: name}),
            template=V1PodTemplateSpec(
                metadata=V1ObjectMeta(labels={DEPLOYMENT_NAME_LABEL: name, **labels}),
                spec=V1PodSpec(containers=[container]),
            ),
        ),
    )
    service = V1Service(
        metadata=V1ObjectMeta(name=name, namespace=namespace, labels=labels),
        spec=V1ServiceSpec(
            selector={DEPLOYMENT_NAME_LABEL: name},
            ports=[V1ServicePort(port=port, target_port=port)],
        ),
    )
    return deployment, service


def _create_route_if_supported(clients: K8sClients, namespace: str, name: str) -> None:
    if not clients.supports_routes:
        return
    route_body = {
        "apiVersion": f"{ROUTE_GROUP}/{ROUTE_VERSION}",
        "kind": "Route",
        "metadata": {"name": name, "namespace": namespace},
        "spec": {"to": {"kind": "Service", "name": name}, "port": {"targetPort": name}},
    }
    try:
        clients.custom_objects.create_namespaced_custom_object(
            group=ROUTE_GROUP, version=ROUTE_VERSION, namespace=namespace, plural="routes", body=route_body,
        )
    except ApiException as exc:
        if exc.status != 409:
            raise


def _deploy_k8s(
    settings: Settings, clients: K8sClients, agent: AgentCatalogEntry, name: str, namespace: str, owner: str,
    env: dict[str, str],
) -> None:
    if not agent.deployment.image:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Catalog entry '{agent.id}' is type 'k8s' but has no image configured",
        )
    deployment, service = _build_k8s_manifests(settings, agent, name, namespace, owner, env)
    try:
        clients.apps_v1.create_namespaced_deployment(namespace=namespace, body=deployment)
        clients.core_v1.create_namespaced_service(namespace=namespace, body=service)
        _create_route_if_supported(clients, namespace, name)
    except ApiException as exc:
        if exc.status == 409:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=f"Deployment '{name}' already exists"
            ) from exc
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc


# --- Helm deployment engine ----------------------------------------------------

def _deploy_helm(
    settings: Settings, agent: AgentCatalogEntry, name: str, namespace: str, owner: str, env: dict[str, str]
) -> None:
    spec = agent.deployment
    if not spec.chart_name:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Catalog entry '{agent.id}' is type 'helm' but has no chartName configured",
        )

    values = {
        "env": env,
        "labels": {
            AGENT_ID_LABEL: agent.id,
            DEPLOYMENT_NAME_LABEL: name,
            OWNER_LABEL: owner,
        },
        "annotations": {
            AGENT_DISPLAY_NAME_ANNOTATION: agent.display_name,
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as values_file:
        yaml.safe_dump(values, values_file)
        values_path = values_file.name

    chart_ref = spec.chart_name
    cmd = [settings.helm_binary, "upgrade", "--install", name, chart_ref, "--namespace", namespace, "-f", values_path]
    if spec.chart_repository:
        cmd += ["--repo", spec.chart_repository]
    if spec.chart_version:
        cmd += ["--version", spec.chart_version]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Helm install failed for '{name}': {result.stderr.strip()}",
        )


# --- OpenClaw auto-deploy (scoped special case) --------------------------------
#
# OpenClaw's chart (the playbook's helm/openclaw)
# has a genuinely different shape than the generic `_deploy_helm` path above:
# it always deploys into a shared `agents` namespace (not the caller's own
# `agent-user-*` namespace), uses a release-name-derived Route host tied to
# Keycloak's oauth2-proxy redirect URIs, and expects specific nested values
# (clusterDomain, openclaw.allowedUsers, oauth2Proxy.allowedEmails, llm.*)
# rather than a flat env/labels map. Handling it as a special case here avoids
# distorting the generic engine for every future agent — this is intentionally
# scoped to OpenClaw only per current requirements; other Helm-based agents
# continue to use `_deploy_helm`.
#
# All catalog entries backed by the OpenClaw chart go through this path, not
# just the original "Standard Assistant" — e.g. "Marketing Assistant" and "HR
# Assistant" are the same chart with a different set of pre-installed ClawHub
# skills (see AgentCatalogEntry.skills and the install-skills init container
# in helm/openclaw/templates/openclaw-deployment.yaml).
OPENCLAW_AGENT_IDS = {"openclaw-standard", "openclaw-marketing", "openclaw-hr"}
OPENCLAW_NAMESPACE = "agents"

# Local-dev fallback: resolve the chart relative to this repo checkout. Only
# correct when the backend runs from a full checkout (true for local dev
# against a remote cluster). Once the backend runs as a standalone OpenShift
# pod built via S2I from just `backend/` (see openshift/backend-buildconfig.yaml),
# the chart won't exist at this path — set `settings.agent_charts_dir` (env
# var `AGENT_CHARTS_DIR`) to wherever it's baked into the image or mounted
# instead. This function is the only place that path is resolved, so fixing
# the container build later only means setting that one env var.
_LOCAL_REPO_CHARTS_DIR = Path(__file__).resolve().parents[3] / "helm" / "agents"


def _openclaw_chart_dir(settings: Settings) -> Path:
    base = Path(settings.agent_charts_dir) if settings.agent_charts_dir else _LOCAL_REPO_CHARTS_DIR
    return base / "openclaw"


def _get_or_create_mlflow_experiment(tracking_uri: str, name: str) -> str | None:
    """Resolve an MLflow experiment's numeric ID by name, creating it if needed.

    Best-effort: any failure (proxy down, RHOAI MLflow unreachable, ...)
    just disables tracing for this deploy rather than blocking it.
    """
    base = tracking_uri.rstrip("/") + "/api/2.0/mlflow/experiments"
    try:
        create = httpx.post(f"{base}/create", json={"name": name}, timeout=10)
        if create.status_code == 200:
            return create.json()["experiment_id"]
        existing = httpx.get(f"{base}/get-by-name", params={"experiment_name": name}, timeout=10)
        if existing.status_code == 200:
            return existing.json()["experiment"]["experiment_id"]
    except httpx.HTTPError:
        pass
    return None


def _deploy_openclaw(
    settings: Settings, agent: AgentCatalogEntry, owner: str, name: str | None, env: dict[str, str]
) -> DeploymentSummary:
    if not settings.k8s_route_base_domain:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="K8S_ROUTE_BASE_DOMAIN must be configured to auto-deploy OpenClaw",
        )
    if not settings.openclaw_client_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "OPENCLAW_CLIENT_SECRET must be configured to auto-deploy OpenClaw — it must "
                "match the secret registered for the 'openclaw-proxy' client in this cluster's "
                "Keycloak realm (see helm/keycloak/values.yaml realm.openclawClient.clientSecret)."
            ),
        )
    chart_dir = _openclaw_chart_dir(settings)
    if not chart_dir.is_dir():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                f"OpenClaw chart not found at {chart_dir}. If this backend is running as a "
                "standalone container (not a full repo checkout), set AGENT_CHARTS_DIR to "
                "wherever the chart was baked into the image or mounted."
            ),
        )

    release_name = f"openclaw-{name or owner}"
    cluster_domain = settings.k8s_route_base_domain

    # Check if a release with this name already exists (duplicate-name guard).
    # --all is required: `helm list` only shows `deployed` releases by
    # default, but `helm upgrade --install` here doesn't pass --wait, so
    # releases can sit at `pending-install` indefinitely and would otherwise
    # be invisible to this check.
    check_cmd = [
        settings.helm_binary, "list", "--all", "--filter", f"^{release_name}$", "-n", OPENCLAW_NAMESPACE, "-o", "json",
    ]
    check_result = subprocess.run(check_cmd, capture_output=True, text=True, timeout=15)
    existing = json_stdlib.loads(check_result.stdout or "[]")
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Deployment '{name or owner}' already exists. Choose a different name.",
        )

    values: dict = {
        "clusterDomain": cluster_domain,
        # Must match this backend's own Keycloak settings — not derived from
        # OpenClaw's own namespace/cluster domain — so a user who's already
        # logged into the marketplace has a reusable SSO session (same
        # Keycloak host + realm = same session cookie) when opening their
        # OpenClaw instance, instead of being prompted to log in again.
        "keycloak": {"url": settings.keycloak_url, "realm": settings.keycloak_realm},
        "openclaw": {"allowedUsers": [owner]},
        "extraAnnotations": {
            # Unlike extraLabels below, annotations allow arbitrary characters
            # (spaces, etc.), so this is the correct home for display names
            # like "Marketing Assistant" / "HR Assistant" that would violate
            # K8s label value syntax if placed in extraLabels instead.
            AGENT_DISPLAY_NAME_ANNOTATION: agent.display_name,
        },
        "oauth2Proxy": {
            "allowedEmails": [f"{owner}@{settings.openclaw_email_domain}"],
            # Shared secret — must match Keycloak's registered client (see
            # settings.openclaw_client_secret docstring in app/config.py).
            "clientSecret": settings.openclaw_client_secret,
            # Unlike clientSecret, this needs no cross-system coordination —
            # it only encrypts/signs *this instance's own* oauth2-proxy
            # session cookie, so generate a fresh one for every deployment
            # rather than reusing a fixed value across every OpenClaw
            # instance ever deployed.
            "cookieSecret": secrets.token_urlsafe(32),
        },
        "extraLabels": {
            settings.k8s_managed_label_key: settings.k8s_managed_label_value,
            OWNER_LABEL: owner,
            AGENT_ID_LABEL: agent.id,
            DEPLOYMENT_NAME_LABEL: release_name,
        },
        "llm": {
            "apiKey": env.get("LLM_API_KEY", ""),
            "apiBase": env.get("LLM_API_BASE", ""),
        },
    }
    if env.get("LLM_MODEL_ID"):
        values["llm"]["models"] = [
            {
                "id": env["LLM_MODEL_ID"],
                "name": env.get("LLM_MODEL_NAME") or env["LLM_MODEL_ID"],
                "api": "openai-completions",
            }
        ]
    if agent.skills:
        # ClawHub skill slugs to pre-install before first start — see the
        # install-skills init container in
        # helm/openclaw/templates/openclaw-deployment.yaml.
        values["openclaw"]["skills"] = agent.skills
    if settings.openclaw_image:
        # Custom image with the MLflow plugin pre-baked (see
        # openshift/openclaw.Dockerfile) — unset falls back to the
        # sub-chart's own upstream-image default.
        values["openclaw"]["image"] = settings.openclaw_image
    if settings.mlflow_tracking_uri:
        # Traces every prompt/response for this agent to MLflow, under an
        # experiment named after its own release — see the
        # install-mlflow-plugin init container in openclaw-deployment.yaml.
        # The plugin only accepts a numeric MLFLOW_EXPERIMENT_ID (no name
        # support), so resolve/create it here rather than in the chart.
        experiment_id = _get_or_create_mlflow_experiment(settings.mlflow_tracking_uri, release_name)
        if experiment_id:
            values["mlflow"] = {
                "enabled": True,
                "trackingUri": settings.mlflow_tracking_uri,
                "experimentId": experiment_id,
            }

    values_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as values_file:
            yaml.safe_dump(values, values_file)
            values_path = values_file.name

        cmd = [
            settings.helm_binary, "upgrade", "--install", release_name, str(chart_dir),
            "--namespace", OPENCLAW_NAMESPACE, "--create-namespace",
            "-f", values_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    finally:
        if values_path:
            os.unlink(values_path)

    if result.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Helm install failed for '{release_name}': {result.stderr.strip()}",
        )

    return DeploymentSummary(
        id=release_name,
        name=release_name,
        agent_id=agent.id,
        agent_display_name=agent.display_name,
        owner=owner,
        namespace=OPENCLAW_NAMESPACE,
        status=DeploymentStatus.PENDING,
        url=f"https://{release_name}-{OPENCLAW_NAMESPACE}.apps.{cluster_domain}",
        created_at=datetime.now(timezone.utc),
        replicas=1,
        ready_replicas=0,
    )


def create_deployment(
    settings: Settings,
    clients: K8sClients,
    agent: AgentCatalogEntry,
    request: CreateDeploymentRequest,
    owner: str,
    namespace: str,
) -> DeploymentSummary:
    env = request.env
    # If the caller (Deploy Wizard) didn't supply LLM credentials — which it
    # deliberately won't, once a per-user llm-config-<owner> ConfigMap
    # exists (see llm_config_service.py) — fill them in from there. Values
    # the caller *did* supply always take precedence, so this never
    # silently overrides an explicit request.
    if not env.get("LLM_API_KEY"):
        llm_env = llm_config_service.get_llm_env(clients, settings, owner)
        if llm_env:
            env = {**llm_env, **env}

    _validate_required_env(agent, env)

    if agent.id in OPENCLAW_AGENT_IDS:
        return _deploy_openclaw(settings, agent, owner, request.name, env)

    name = _deployment_name(agent, request.name)

    if agent.deployment.type == "helm":
        _deploy_helm(settings, agent, name, namespace, owner, env)
    else:
        _deploy_k8s(settings, clients, agent, name, namespace, owner, env)

    return get_deployment(settings, clients, namespace, name, owner)


# --- Read / lifecycle operations ----------------------------------------------

def _list_in_namespace(
    settings: Settings, clients: K8sClients, namespace: str, owner: str
) -> list[DeploymentSummary]:
    label_selector = ",".join(f"{k}={v}" for k, v in _managed_labels(settings).items())
    try:
        result = clients.apps_v1.list_namespaced_deployment(namespace=namespace, label_selector=label_selector)
    except ApiException as exc:
        if exc.status == 404:
            return []
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc

    summaries = []
    for deployment in result.items:
        labels = deployment.metadata.labels or {}
        if labels.get(OWNER_LABEL) != owner:
            continue
        summaries.append(_to_summary(clients, settings, namespace, deployment))
    return summaries


def list_deployments(settings: Settings, clients: K8sClients, namespace: str, owner: str) -> list[DeploymentSummary]:
    summaries = _list_in_namespace(settings, clients, namespace, owner)
    if namespace != OPENCLAW_NAMESPACE:
        summaries += _list_in_namespace(settings, clients, OPENCLAW_NAMESPACE, owner)
    return summaries


def _resolve_deployment(clients: K8sClients, user_namespace: str, deployment_id: str, owner: str):
    """Find a deployment the caller owns, searching their own namespace and
    the shared `agents` namespace (Helm-deployed agents like OpenClaw live
    there instead of `agent-user-*`). Returns (namespace, deployment) or
    raises 404 if not found/not owned in either location."""
    namespaces_to_check = [user_namespace]
    if user_namespace != OPENCLAW_NAMESPACE:
        namespaces_to_check.append(OPENCLAW_NAMESPACE)

    for ns in namespaces_to_check:
        try:
            deployment = clients.apps_v1.read_namespaced_deployment(name=deployment_id, namespace=ns)
        except ApiException as exc:
            if exc.status == 404:
                continue
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc
        if (deployment.metadata.labels or {}).get(OWNER_LABEL) == owner:
            return ns, deployment

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Deployment '{deployment_id}' not found")


def get_deployment(
    settings: Settings, clients: K8sClients, namespace: str, deployment_id: str, owner: str
) -> DeploymentSummary:
    resolved_namespace, deployment = _resolve_deployment(clients, namespace, deployment_id, owner)
    return _to_summary(clients, settings, resolved_namespace, deployment)


def _to_summary(clients: K8sClients, settings: Settings, namespace: str, deployment) -> DeploymentSummary:
    labels = deployment.metadata.labels or {}
    annotations = deployment.metadata.annotations or {}
    name = deployment.metadata.name
    agent_id = labels.get(AGENT_ID_LABEL, "unknown")
    # Falls back to agent_id for deployments created before this annotation
    # existed, or for the OpenClaw path where it's stored as a label instead.
    agent_display_name = (
        annotations.get(AGENT_DISPLAY_NAME_ANNOTATION) or labels.get(AGENT_DISPLAY_NAME_ANNOTATION) or agent_id
    )
    created_at = deployment.metadata.creation_timestamp
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return DeploymentSummary(
        id=name,
        name=name,
        agent_id=agent_id,
        agent_display_name=agent_display_name,
        owner=labels.get(OWNER_LABEL, "unknown"),
        namespace=namespace,
        status=_derive_status(deployment),
        url=_route_url(clients, settings, namespace, name),
        created_at=created_at,
        replicas=deployment.spec.replicas or 0,
        ready_replicas=deployment.status.ready_replicas or 0,
    )


def stop_deployment(clients: K8sClients, namespace: str, deployment_id: str, owner: str) -> None:
    resolved_namespace = _assert_owned(clients, namespace, deployment_id, owner)
    patch = {"spec": {"replicas": 0}}
    try:
        clients.apps_v1.patch_namespaced_deployment_scale(
            name=deployment_id, namespace=resolved_namespace, body=patch
        )
    except ApiException as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc


def restart_deployment(clients: K8sClients, namespace: str, deployment_id: str, owner: str) -> None:
    resolved_namespace = _assert_owned(clients, namespace, deployment_id, owner)
    now = datetime.now(timezone.utc).isoformat()
    patch = {
        "spec": {
            "replicas": 1,
            "template": {"metadata": {"annotations": {"kubectl.kubernetes.io/restartedAt": now}}},
        }
    }
    try:
        clients.apps_v1.patch_namespaced_deployment(name=deployment_id, namespace=resolved_namespace, body=patch)
    except ApiException as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc


def _is_helm_release(settings: Settings, namespace: str, name: str) -> bool:
    # --all is required: `helm list` only shows `deployed` releases by
    # default, and releases created by `_deploy_openclaw`'s `helm upgrade
    # --install` (no --wait) commonly sit at `pending-install` indefinitely.
    # Without --all, this always returns False for those, so delete_deployment
    # falls through to raw k8s deletes and never calls `helm uninstall` —
    # orphaning the release record, ConfigMaps, Secret, and PVC.
    cmd = [settings.helm_binary, "list", "--all", "--filter", f"^{name}$", "-n", namespace, "-o", "json"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        return False
    if result.returncode != 0:
        return False
    try:
        return bool(json_stdlib.loads(result.stdout or "[]"))
    except json_stdlib.JSONDecodeError:
        return False


def _helm_uninstall(settings: Settings, clients: K8sClients, namespace: str, name: str) -> None:
    cmd = [settings.helm_binary, "uninstall", name, "-n", namespace]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Helm uninstall failed for '{name}': {result.stderr.strip()}",
        )
    # `helm uninstall` removes everything the chart templated, but PVCs are
    # commonly left to outlive a release by design — clean it up explicitly
    # since a fresh redeploy under the same name shouldn't inherit old data.
    # Best-effort: OpenClaw's chart names its PVC `<release>-data`.
    try:
        clients.core_v1.delete_namespaced_persistent_volume_claim(name=f"{name}-data", namespace=namespace)
    except ApiException:
        pass


def delete_deployment(settings: Settings, clients: K8sClients, namespace: str, deployment_id: str, owner: str) -> None:
    resolved_namespace = _assert_owned(clients, namespace, deployment_id, owner)

    # Helm-managed releases (e.g. OpenClaw) need `helm uninstall` to clean up
    # every chart-templated resource (Secrets, ConfigMaps, PVC, Route) — a
    # raw Deployment delete would orphan the rest.
    if _is_helm_release(settings, resolved_namespace, deployment_id):
        _helm_uninstall(settings, clients, resolved_namespace, deployment_id)
        return

    try:
        clients.apps_v1.delete_namespaced_deployment(name=deployment_id, namespace=resolved_namespace)
    except ApiException as exc:
        if exc.status != 404:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=exc.reason) from exc

    for cleanup in (
        lambda: clients.core_v1.delete_namespaced_service(name=deployment_id, namespace=resolved_namespace),
        lambda: clients.custom_objects.delete_namespaced_custom_object(
            group=ROUTE_GROUP, version=ROUTE_VERSION, namespace=resolved_namespace, plural="routes", name=deployment_id,
        ),
    ):
        try:
            cleanup()
        except ApiException:
            pass  # Best-effort cleanup of associated Service/Route.


def _assert_owned(clients: K8sClients, namespace: str, deployment_id: str, owner: str) -> str:
    resolved_namespace, _ = _resolve_deployment(clients, namespace, deployment_id, owner)
    return resolved_namespace
