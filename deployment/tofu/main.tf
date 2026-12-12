terraform {
  required_version = ">= 1.6.0"

  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.16"
    }
  }
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig_path
  }
}

resource "helm_release" "shelfwatch" {
  name             = "shelfwatch"
  chart            = "${path.module}/../helm/shelfwatch"
  namespace        = var.namespace
  create_namespace = true
  values           = [file("${path.module}/../helm/shelfwatch/values-${var.environment}.yaml")]
  wait             = true
  timeout          = 300
}
