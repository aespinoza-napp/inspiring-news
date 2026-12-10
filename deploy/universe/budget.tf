# An e-mail to the billing account's administrators at 50%, 90% and 100%
# of `monthly_budget`, so a cost nobody expected is seen within days, not
# at the end of the month. A budget alerts; it never stops anything.
# Only with `billing_account` set.

resource "google_billing_budget" "universe" {
  count = var.billing_account != "" ? 1 : 0

  billing_account = var.billing_account
  display_name    = "${var.name}: the universe on demand"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }

  amount {
    specified_amount {
      units = tostring(var.monthly_budget)
    }
  }

  dynamic "threshold_rules" {
    for_each = [0.5, 0.9, 1.0]
    content {
      threshold_percent = threshold_rules.value
    }
  }

  depends_on = [google_project_service.apis]
}
