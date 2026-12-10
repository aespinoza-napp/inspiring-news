# Firebase Hosting: the universe as files, over Google's CDN with HTTPS,
# at https://<hosting_site_id>.web.app (a domain of your own can be added in
# the Firebase console). Free up to 10 GB stored and 10 GB sent a month.
#
# Terraform makes the site; what it serves is deployed by the updater with
# firebase-tools (deploy/universe/hosting/firebase.json): the built
# universe, the map's files from scripts/export_universe.py, and the two
# paths sent to Cloud Run (api.tf).

resource "google_firebase_project" "this" {
  provider = google-beta
  project  = var.project_id

  depends_on = [google_project_service.apis]
}

resource "google_firebase_hosting_site" "universe" {
  provider = google-beta
  project  = var.project_id
  site_id  = var.hosting_site_id

  depends_on = [google_firebase_project.this]
}
