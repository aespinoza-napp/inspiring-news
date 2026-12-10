terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source = "hashicorp/google"
      # The line deploy/gcp/ uses.
      version = "~> 7.36"
    }
    # Firebase (the project and its Hosting site) is in the beta provider.
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 7.36"
    }
  }
}
