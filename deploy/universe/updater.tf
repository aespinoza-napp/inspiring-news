# The updater: a Spot VM that is stopped except while it updates. It
# boots (by the schedule below or by a person: `terraform output
# update_now`), runs deploy/universe/updater/run.sh from the repository at
# `repo_ref`, and powers itself off. Stopped, it costs its disk alone.
#
# Spot: a fraction of the on-demand price, and Google may stop it at any
# time - then the update simply ends unfinished, the universe keeps the
# last one, and the next start picks up where it left (a post counts as
# brought in only once the graph has it). The disk keeps the graph, the
# lake, the photos, the models and the built images from one run to the
# next, so only the first boot builds and downloads everything.

resource "google_compute_network" "updater" {
  name                    = "${var.name}-net"
  auto_create_subnetworks = false

  depends_on = [google_project_service.apis]
}

resource "google_compute_subnetwork" "updater" {
  name          = "${var.name}-subnet"
  network       = google_compute_network.updater.id
  region        = var.region
  ip_cidr_range = "10.20.0.0/24"
}

# Nothing comes in but SSH from Identity-Aware Proxy, for a person looking
# at a run (`gcloud compute ssh --tunnel-through-iap`). It serves nothing.
resource "google_compute_firewall" "iap_ssh" {
  name    = "${var.name}-iap-ssh"
  network = google_compute_network.updater.name

  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["${var.name}-updater"]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_compute_instance" "updater" {
  name         = "${var.name}-updater"
  machine_type = var.updater_machine_type
  zone         = var.zone
  tags         = ["${var.name}-updater"]
  labels       = { app = var.name }

  allow_stopping_for_update = true

  scheduling {
    provisioning_model          = "SPOT"
    preemptible                 = true
    automatic_restart           = false
    on_host_maintenance         = "TERMINATE"
    instance_termination_action = "STOP"
  }

  boot_disk {
    # Deleted with the VM: it is the updater's working copy. The record is
    # the seed (this machine's stack) and what each update deployed.
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = var.updater_disk_gb
      type  = "pd-standard"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.updater.id

    # An ephemeral address, for its own requests out (the site's API,
    # Docker Hub, the models once): charged only while it runs.
    access_config {}
  }

  service_account {
    email = google_service_account.updater.email
    # The account's roles are what limit it (main.tf).
    scopes = ["cloud-platform"]
  }

  metadata = {
    # CRs stripped, as deploy/gcp/vm.tf does: a Windows checkout's CRLF
    # breaks bash on the first line.
    startup-script = replace(templatefile("${path.module}/updater/startup.sh.tftpl", {
      repo_url        = var.repo_url
      repo_ref        = var.repo_ref
      project_id      = var.project_id
      region          = var.region
      seed_bucket     = google_storage_bucket.seed.name
      snapshot_bucket = google_storage_bucket.snapshot.name
      image_repo      = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
      api_service     = google_cloud_run_v2_service.api.name
      hosting_site    = google_firebase_hosting_site.universe.site_id
      max_minutes     = var.updater_max_minutes
    }), "\r", "")
    enable-oslogin = "TRUE"
  }

  depends_on = [
    google_storage_bucket_iam_member.updater_seed,
    google_storage_bucket_iam_member.updater_snapshot,
    google_artifact_registry_repository_iam_member.updater,
    google_cloud_run_v2_service_iam_member.updater,
    google_service_account_iam_member.updater_acts_as_api,
    google_project_iam_member.updater,
  ]
}

# ---------------------------------------------------------------------
# The schedule: Cloud Scheduler starts the VM (Compute Engine's own
# `instances.start`, as its account); the VM does the rest. A start while
# it already runs does nothing.
# ---------------------------------------------------------------------

resource "google_compute_instance_iam_member" "scheduler_starts_updater" {
  instance_name = google_compute_instance.updater.name
  zone          = var.zone
  role          = "roles/compute.instanceAdmin.v1"
  member        = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "update" {
  count = var.schedule != "" ? 1 : 0

  name        = "${var.name}-update"
  region      = var.region
  description = "Starts the universe's updater VM, which updates the universe and powers off."
  schedule    = var.schedule
  time_zone   = "Europe/Madrid"

  attempt_deadline = "60s"

  retry_config {
    retry_count = 2
  }

  http_target {
    http_method = "POST"
    uri         = "https://compute.googleapis.com/compute/v1/projects/${var.project_id}/zones/${var.zone}/instances/${google_compute_instance.updater.name}/start"

    oauth_token {
      service_account_email = google_service_account.scheduler.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  depends_on = [google_compute_instance_iam_member.scheduler_starts_updater]
}
