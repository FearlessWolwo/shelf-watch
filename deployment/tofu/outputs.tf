output "namespace" {
  description = "Provisioned Kubernetes namespace"
  value       = kubernetes_namespace.env.metadata[0].name
}

output "helm_release_status" {
  description = "Status of the ShelfWatch Helm release"
  value       = helm_release.shelfwatch.status
}
