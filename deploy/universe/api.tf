# The search and For you (src/map_app.py) on Cloud Run: the only code a
# reader's request reaches, and only for what depends on what they type or
# follow. Scaled to zero: no instance, no cost, between searches; the
# first one after a quiet spell waits a few seconds for an instance.
#
# The graph is the snapshot the updater writes, mounted from its bucket
# read-only (a Cloud Storage volume: second-generation instances). The
# image starts as Google's placeholder and the updater replaces it with
# the one it builds from the commit it runs, so Terraform leaves the image
# alone after creating the service.

resource "google_cloud_run_v2_service" "api" {
  name                = "${var.name}-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account                  = google_service_account.api.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2"
    max_instance_request_concurrency = 40
    timeout                          = "30s"

    scaling {
      min_instance_count = 0
      max_instance_count = var.api_max_instances
    }

    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello"

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        # CPU only while a request is answered: billed by request.
        cpu_idle          = true
        startup_cpu_boost = true
      }

      env {
        name  = "MAP_SNAPSHOT"
        value = "/snapshot/universe-snapshot.json"
      }

      volume_mounts {
        name       = "snapshot"
        mount_path = "/snapshot"
      }
    }

    volumes {
      name = "snapshot"
      gcs {
        bucket    = google_storage_bucket.snapshot.name
        read_only = true
      }
    }
  }

  lifecycle {
    # The updater's `gcloud run services update --image` owns these.
    ignore_changes = [
      template[0].containers[0].image,
      template[0].revision,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_project_service.apis,
    google_storage_bucket_iam_member.api_snapshot,
  ]
}

# Open to anyone, like the map's routes on the backend: a search is what
# the universe asks for any reader. An organisation policy that forbids
# allUsers (domain-restricted sharing) refuses this binding.
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.api.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# The updater deploys new revisions of this service, and no other.
resource "google_cloud_run_v2_service_iam_member" "updater" {
  name     = google_cloud_run_v2_service.api.name
  location = var.region
  role     = "roles/run.developer"
  member   = "serviceAccount:${google_service_account.updater.email}"
}
