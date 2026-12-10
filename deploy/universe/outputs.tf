output "universe_url" {
  description = "Where readers find the universe."
  value       = "https://${google_firebase_hosting_site.universe.site_id}.web.app/"
}

output "api_url" {
  description = "Cloud Run's own address for the search (the universe reaches it through Hosting, at /api/map/search)."
  value       = google_cloud_run_v2_service.api.uri
}

output "seed_bucket" {
  description = "Where scripts/gcp_seed.sh uploads this machine's graph, lake and photos, before the updater's first boot."
  value       = google_storage_bucket.seed.name
}

output "snapshot_bucket" {
  value = google_storage_bucket.snapshot.name
}

output "update_now" {
  description = "Run an update now, after a publication: starts the updater, which powers off when done."
  value       = "gcloud compute instances start ${google_compute_instance.updater.name} --zone ${var.zone} --project ${var.project_id}"
}

output "follow_update" {
  description = "Watch an update as it runs (the VM's console)."
  value       = "gcloud compute instances tail-serial-port-output ${google_compute_instance.updater.name} --zone ${var.zone} --project ${var.project_id} | grep --line-buffered universe-updater"
}

output "last_update" {
  description = "What the last update did."
  value       = "gcloud storage cat gs://${google_storage_bucket.seed.name}/updates/latest.json"
}
