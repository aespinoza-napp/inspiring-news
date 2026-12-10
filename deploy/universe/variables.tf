variable "project_id" {
  type        = string
  description = "The Google Cloud project, with a billing account (Firebase's Blaze plan: Cloud Run needs one; the free quotas still apply)."
}

variable "region" {
  type = string
  # Belgium: a region Firebase Hosting can send requests to Cloud Run in,
  # and Cloud Run's lower price tier. Madrid (europe-southwest1) is neither.
  description = "Where Cloud Run, the buckets, the image registry and the schedule live."
  default     = "europe-west1"
}

variable "zone" {
  type        = string
  description = "The updater VM's zone, in `region`."
  default     = "europe-west1-b"
}

variable "name" {
  type        = string
  description = "Prefix of every resource's name."
  default     = "universe"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}[a-z0-9]$", var.name))
    error_message = "3 to 20 lowercase letters, digits and hyphens, starting with a letter."
  }
}

variable "hosting_site_id" {
  type        = string
  description = "The Firebase Hosting site: the universe is at https://<this>.web.app. Unique across all of Firebase."

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{4,28}[a-z0-9]$", var.hosting_site_id))
    error_message = "6 to 30 lowercase letters, digits and hyphens."
  }
}

variable "repo_url" {
  type        = string
  description = "The repository the updater clones. Public: the VM needs no credentials."
  default     = "https://github.com/aespinoza-napp/inspiring-news.git"
}

variable "repo_ref" {
  type        = string
  description = "The branch or tag every update runs: push to it, and the next update uses it."
  default     = "main"
}

variable "schedule" {
  type        = string
  description = "When the updater runs by itself (cron, in Madrid's time). Empty: only when started by hand."
  default     = "0 7 * * 1"
}

variable "updater_machine_type" {
  type = string
  # 8 GB: inference/ (GLiNER, the sentiment and embedding models, ~2 GiB
  # working set), Neo4j (1.5 GB cap) and the backend, with the builds.
  description = "The updater VM, while it runs."
  default     = "e2-standard-2"
}

variable "updater_disk_gb" {
  type = number
  # The images (backend, inference, Neo4j, node), the models, the graph,
  # the lake and the photos. Standard disk: paid while the VM is stopped,
  # so the cheapest kind.
  description = "The updater's standard persistent disk, GB."
  default     = 50
}

variable "updater_max_minutes" {
  type        = number
  description = "The VM powers itself off after this long whatever happens. The first boot builds every image and downloads the models."
  default     = 150
}

variable "api_max_instances" {
  type        = number
  description = "Cloud Run's ceiling for the search and For you: what a flood of requests can cost at most."
  default     = 2
}

variable "billing_account" {
  type        = string
  description = "The billing account's id (XXXXXX-XXXXXX-XXXXXX), for the budget alert. Empty: no budget."
  default     = ""
}

variable "monthly_budget" {
  type        = number
  description = "The budget alert's amount a month, in the billing account's currency: e-mails at 50%, 90% and 100%."
  default     = 5
}
