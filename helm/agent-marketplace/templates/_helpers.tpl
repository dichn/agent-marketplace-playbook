{{- define "agent-marketplace.name" -}}
{{- .Chart.Name -}}
{{- end -}}

{{- define "agent-marketplace.fullname" -}}
{{- .Release.Name -}}
{{- end -}}

{{- define "agent-marketplace.labels" -}}
app.kubernetes.io/name: {{ include "agent-marketplace.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "agent-marketplace.frontend.fullname" -}}
{{ include "agent-marketplace.fullname" . }}-frontend
{{- end -}}

{{- define "agent-marketplace.backend.fullname" -}}
{{ include "agent-marketplace.fullname" . }}-backend
{{- end -}}

{{- define "agent-marketplace.frontend.selectorLabels" -}}
app.kubernetes.io/name: {{ include "agent-marketplace.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/component: frontend
{{- end -}}

{{- define "agent-marketplace.backend.selectorLabels" -}}
app.kubernetes.io/name: {{ include "agent-marketplace.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/component: backend
{{- end -}}

{{- define "agent-marketplace.backend.serviceAccountName" -}}
{{- if .Values.backend.serviceAccount.create -}}
{{- .Values.backend.serviceAccount.name | default (include "agent-marketplace.backend.fullname" .) -}}
{{- else -}}
{{- .Values.backend.serviceAccount.name | default "default" -}}
{{- end -}}
{{- end -}}

{{- /* Fixed name (not release-prefixed) so the in-cluster DNS name
      ("mlflow.<namespace>.svc") stays stable regardless of release name —
      only one MLflow tracing proxy (see helm/templates/mlflow/) is
      expected per namespace. */ -}}
{{- define "agent-marketplace.mlflow.fullname" -}}
mlflow
{{- end -}}
