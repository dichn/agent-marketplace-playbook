{{- define "openclaw.clusterDomain" -}}
{{- required "clusterDomain is required (e.g. --set clusterDomain=cluster-xxx.example.com)" .Values.clusterDomain -}}
{{- end -}}

{{/*
No example username/cluster is baked in as a default anywhere in this chart
— every install must supply real caller-specific values. These two fail loudly
instead of silently deploying with an empty allow-list.
*/}}
{{- define "openclaw.allowedUsers" -}}
{{- if not .Values.openclaw.allowedUsers -}}
{{- fail "openclaw.allowedUsers is required (e.g. --set openclaw.allowedUsers[0]=<username>)" -}}
{{- end -}}
{{- .Values.openclaw.allowedUsers | toJson -}}
{{- end -}}

{{- define "openclaw.allowedEmails" -}}
{{- if not .Values.oauth2Proxy.allowedEmails -}}
{{- fail "oauth2Proxy.allowedEmails is required (e.g. --set oauth2Proxy.allowedEmails[0]=<username>@openclaw.local)" -}}
{{- end -}}
{{- end -}}

{{- define "openclaw.clientSecret" -}}
{{- required "oauth2Proxy.clientSecret is required — must match the secret registered for the openclaw-proxy client in the target Keycloak realm (helm/keycloak's realm.openclawClient.clientSecret)" .Values.oauth2Proxy.clientSecret -}}
{{- end -}}

{{- define "openclaw.cookieSecret" -}}
{{- required "oauth2Proxy.cookieSecret is required (e.g. --set oauth2Proxy.cookieSecret=$(openssl rand -base64 32)) — generate a FRESH value per instance, never reuse one across deployments" .Values.oauth2Proxy.cookieSecret -}}
{{- end -}}

{{- define "openclaw.appsDomain" -}}
apps.{{ include "openclaw.clusterDomain" . }}
{{- end -}}

{{- define "openclaw.openclawHost" -}}
{{ .Release.Name }}-{{ .Values.namespace }}.{{ include "openclaw.appsDomain" . }}
{{- end -}}

{{- define "openclaw.keycloakUrl" -}}
{{- required "keycloak.url is required (e.g. --set keycloak.url=https://keycloak.apps.<clusterDomain>)" .Values.keycloak.url -}}
{{- end -}}

{{- define "openclaw.keycloakRealm" -}}
{{- required "keycloak.realm is required (e.g. --set keycloak.realm=openclaw)" .Values.keycloak.realm -}}
{{- end -}}

{{/*
URL-encoded logout redirect for nginx sub_filter.
*/}}
{{- define "openclaw.logoutHref" -}}
{{- $kcUrl := include "openclaw.keycloakUrl" . -}}
{{- $kcRealm := include "openclaw.keycloakRealm" . -}}
{{- $ocHost := include "openclaw.openclawHost" . -}}
/oauth2/sign_out?rd={{ $kcUrl | urlquery }}%2Frealms%2F{{ $kcRealm }}%2Fprotocol%2Fopenid-connect%2Flogout%3Fclient_id%3D{{ .Values.oauth2Proxy.clientId }}%26post_logout_redirect_uri%3Dhttps%253A%252F%252F{{ $ocHost }}
{{- end -}}
