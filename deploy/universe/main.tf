# The universe on demand (2026-12-10; docs/decisions/deployment.md, "The
# universe on Google Cloud, not used"; the runbook in deploy/universe/README.md).
#
# Nothing here runs between updates:
#
#   readers ──> Firebase Hosting: the page, the map, each story's links and
#               words, the photos - files (hosting.tf)
#                  └─ /api/map/search, /api/map/for-you ──> Cloud Run, scaled
#                     to zero, over the graph's snapshot (api.tf)
#   Cloud Scheduler, weekly, or a person ──> starts the updater, a Spot VM
#               that brings the site's new posts into its graph, writes the
#               snapshot and the files, deploys both and powers off
#               (updater.tf, updater/run.sh)
#
# This file: the APIs, the two buckets, the image registry and the three
# identities, each with only what it uses.

resource "google_project_service" "apis" {
  for_each = toset(concat([
    "compute.googleapis.com",
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "storage.googleapis.com",
    "cloudscheduler.googleapis.com",
    "iam.googleapis.com",
    "logging.googleapis.com",
    "firebase.googleapis.com",
    "firebasehosting.googleapis.com",
  ], var.billing_account != "" ? ["billingbudgets.googleapis.com"] : []))

  service = each.value

  # Destroying this deployment must not switch an API off for anything
  # else in the project.
  disable_on_destroy = false
}

data "google_project" "this" {
  project_id = var.project_id
}

# ---------------------------------------------------------------------
# Buckets. Two, so the public service can read the snapshot and nothing
# else: the seed holds the graph's dump and the lake.
# ---------------------------------------------------------------------

# What the updater's first boot restores (scripts/gcp_seed.sh uploads it
# from this machine's stack, as for deploy/gcp/), and each update's report
# (updates/latest.json). Private: the updater only.
resource "google_storage_bucket" "seed" {
  name                        = "${var.project_id}-${var.name}-seed"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  depends_on = [google_project_service.apis]
}

# The graph's snapshot, which Cloud Run mounts read-only (api.tf). One
# object, replaced whole by each update; the last three kept, so a bad one
# can be put back by hand.
resource "google_storage_bucket" "snapshot" {
  name                        = "${var.project_id}-${var.name}-snapshot"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      num_newer_versions = 3
      with_state         = "ARCHIVED"
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.apis]
}

# ---------------------------------------------------------------------
# The search's image, built by the updater from the commit it runs
# (docker/universe-api.Dockerfile). The newest three kept: inside the
# registry's free half gigabyte.
# ---------------------------------------------------------------------

resource "google_artifact_registry_repository" "images" {
  repository_id = var.name
  location      = var.region
  format        = "DOCKER"
  description   = "The universe's search and For you (src/map_app.py)."

  cleanup_policy_dry_run = false

  cleanup_policies {
    id     = "keep-newest-3"
    action = "KEEP"
    most_recent_versions {
      keep_count = 3
    }
  }

  cleanup_policies {
    id     = "delete-the-rest"
    action = "DELETE"
    condition {
      tag_state = "ANY"
    }
  }

  depends_on = [google_project_service.apis]
}

# ---------------------------------------------------------------------
# Identities. Never the default compute account, which is an Editor of
# the whole project.
# ---------------------------------------------------------------------

# The updater VM: reads the seed, writes the snapshot and its report,
# pushes the search's image and points Cloud Run at it, and deploys the
# Hosting site.
resource "google_service_account" "updater" {
  account_id   = "${var.name}-updater"
  display_name = "Universe updater (Spot VM)"

  depends_on = [google_project_service.apis]
}

# Cloud Run's: reads the snapshot bucket, nothing else.
resource "google_service_account" "api" {
  account_id   = "${var.name}-api"
  display_name = "Universe search and For you (Cloud Run)"

  depends_on = [google_project_service.apis]
}

# Cloud Scheduler's: may start the updater VM, nothing else.
resource "google_service_account" "scheduler" {
  account_id   = "${var.name}-scheduler"
  display_name = "Universe weekly update (Cloud Scheduler)"

  depends_on = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "updater_seed" {
  bucket = google_storage_bucket.seed.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.updater.email}"
}

resource "google_storage_bucket_iam_member" "updater_snapshot" {
  bucket = google_storage_bucket.snapshot.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.updater.email}"
}

resource "google_storage_bucket_iam_member" "api_snapshot" {
  bucket = google_storage_bucket.snapshot.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.api.email}"
}

resource "google_artifact_registry_repository_iam_member" "updater" {
  repository = google_artifact_registry_repository.images.name
  location   = var.region
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.updater.email}"
}

# Deploying a new revision runs it as the api account: the updater must be
# allowed to act as that one account.
resource "google_service_account_iam_member" "updater_acts_as_api" {
  service_account_id = google_service_account.api.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.updater.email}"
}

# Firebase Hosting has no per-site role: deploying any site of the project.
# Its logs, as every VM's.
resource "google_project_iam_member" "updater" {
  for_each = toset([
    "roles/firebasehosting.admin",
    "roles/logging.logWriter",
  ])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.updater.email}"
}
