# user_project_override with a billing project: the budget (budget.tf) and
# Firebase's APIs refuse a person's own credentials without a quota
# project to bill the call to; it changes nothing else.
provider "google" {
  project               = var.project_id
  region                = var.region
  zone                  = var.zone
  billing_project       = var.project_id
  user_project_override = true
}

provider "google-beta" {
  project               = var.project_id
  region                = var.region
  zone                  = var.zone
  billing_project       = var.project_id
  user_project_override = true
}
