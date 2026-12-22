{{- define "keycloak.clusterDomain" -}}
{{- required "clusterDomain is required (e.g. --set clusterDomain=cluster-xxx.example.com)" .Values.clusterDomain -}}
{{- end -}}

{{- define "keycloak.appsDomain" -}}
apps.{{ include "keycloak.clusterDomain" . }}
{{- end -}}

{{- define "keycloak.host" -}}
keycloak-{{ .Release.Namespace }}.{{ include "keycloak.appsDomain" . }}
{{- end -}}

{{- define "keycloak.openclawClientSecret" -}}
{{- required "realm.openclawClient.clientSecret is required (e.g. --set realm.openclawClient.clientSecret=$(openssl rand -hex 32)) — pass the SAME value to the marketplace backend's OPENCLAW_CLIENT_SECRET" .Values.realm.openclawClient.clientSecret -}}
{{- end -}}

{{- define "keycloak.backendClientSecret" -}}
{{- required "realm.marketplace.backendClientSecret is required (e.g. --set realm.marketplace.backendClientSecret=$(openssl rand -hex 32)) — pass the SAME value to the marketplace backend's KEYCLOAK_CLIENT_SECRET" .Values.realm.marketplace.backendClientSecret -}}
{{- end -}}
