output "namespace" {
  description = "Target Kubernetes namespace"
  value       = var.namespace
}

output "helm_release_status" {
  description = "Status of the ShelfWatch Helm release"
  value       = helm_release.shelfwatch.status
}
