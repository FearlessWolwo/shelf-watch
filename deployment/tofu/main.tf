terraform {
  required_version = ">= 1.6.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.33"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.16"
    }
  }
}

provider "kubernetes" {
  config_path = var.kubeconfig_path
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig_path
  }
}

resource "kubernetes_namespace" "env" {
  metadata {
    name = var.namespace
  }
}

resource "helm_release" "shelfwatch" {
  name       = "shelfwatch"
  chart      = "${path.module}/../helm/shelfwatch"
  namespace  = kubernetes_namespace.env.metadata[0].name
  values     = [file("${path.module}/../helm/shelfwatch/values-${var.environment}.yaml")]
  wait       = true
  timeout    = 300
}
