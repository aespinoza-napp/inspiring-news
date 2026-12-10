"""
The universe on Google Cloud (deploy/universe/, 2026-12-10; docs/decisions/
deployment.md, "The universe on Google Cloud, not used"), held by tests:
what the updater starts, what Hosting sends to Cloud Run, what the search's
image holds, and that nothing in that deployment runs, listens or costs
between updates. No network, no Docker, no cloud. The export, which the
universe on the site uses as well, is tested in test_universe_on_the_site.py.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import src.api.map_routes as map_routes
from src.main import app
from tests.services.news_map.test_snapshot import files, reads  # noqa: F401 - the fixture
from src.services.news_map.graph_source import GraphMapIndex
from tests.test_deployment_config import ComposeLoader

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy" / "universe"
DOCKER = ROOT / "docker"


def load_script(name: str, path: Path):

    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

    return module


# ----------------------------------------------------------------------
# The updater: what it starts and what it runs
# ----------------------------------------------------------------------


def test_the_updater_starts_the_graph_the_models_and_the_backend_only():

    base = yaml.load((DOCKER / "docker-compose.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)["services"]
    prod = yaml.load((DOCKER / "docker-compose.prod.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)["services"]
    updater = yaml.load((DOCKER / "docker-compose.updater.yml").read_text(encoding="utf-8"), Loader=ComposeLoader)["services"]

    started = {name for name in {**base, **prod} if "profiles" not in updater.get(name, {}) and "profiles" not in base[name] | prod.get(name, {})}
    assert started == {"neo4j", "inference", "backend"}

    tag, waits = updater["backend"]["depends_on"]
    assert tag == "!override" and set(waits) == {"neo4j", "inference"}


def test_the_updater_runs_the_laptops_command_and_always_powers_off():

    run = (DEPLOY / "updater" / "run.sh").read_text(encoding="utf-8")
    startup = (DEPLOY / "updater" / "startup.sh.tftpl").read_text(encoding="utf-8")

    assert "update_app.py\" --no-start --no-prototype --no-news" in run
    assert "-f docker-compose.updater.yml" in run and "up -d --build --remove-orphans neo4j inference backend" in run
    assert "trap finish EXIT" in run and re.search(r"finish\(\) \{.*?poweroff", run, flags=re.DOTALL)
    # The failsafe, before anything can fail: whatever happens, it powers off.
    assert startup.index("shutdown -P") < startup.index("git clone")
    # Deployed only after the export succeeded: set -e stops before it.
    assert run.index("export_universe.py") < run.index("deploy_api\n") < run.index("DEPLOYED=true")
    assert "set -euo pipefail" in run

    # Its passwords are made on its disk and never printed.
    assert "secrets.token_hex" in run and not re.search(r"(log|echo)[^\n]*secrets\.env", run)


# ----------------------------------------------------------------------
# Hosting, Cloud Run and the search's image
# ----------------------------------------------------------------------


def test_hosting_sends_only_the_search_and_for_you_to_cloud_run():

    hosting = json.loads((DEPLOY / "hosting" / "firebase.json").read_text(encoding="utf-8"))["hosting"]

    assert [(rule["source"], set(rule)) for rule in hosting["rewrites"]] == [
        ("/api/map/search", {"source", "run"}), ("/api/map/for-you", {"source", "run"}),
    ]
    caching = {rule["source"]: rule["headers"][0]["value"] for rule in hosting["headers"]}
    # The map is asked again every visit (a new update shows at once), the bundles never.
    assert caching["/data/**"] == "no-cache" and "immutable" in caching["/_astro/**"]
    assert hosting["public"] == "public"


def test_the_search_image_holds_the_code_and_the_source_list_and_nothing_else():

    dockerfile = (DOCKER / "universe-api.Dockerfile").read_text(encoding="utf-8")
    ignore = [line.strip() for line in (DOCKER / "universe-api.Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines()
              if line.strip() and not line.startswith("#")]

    assert ignore[0] == "*" and set(ignore) >= {"!src/", "!data/sources/", "!pyproject.toml", "!uv.lock"}
    assert "!.env" not in ignore and "--extra browser" not in dockerfile and "playwright" not in dockerfile.lower()
    assert "MAP_SOURCE=snapshot" in dockerfile and "src.map_app:app" in dockerfile
    assert re.search(r"^USER universe$", dockerfile, flags=re.MULTILINE)


def test_cloud_run_scales_to_zero_reads_the_snapshot_and_keeps_the_updaters_image():

    api = (DEPLOY / "api.tf").read_text(encoding="utf-8")

    assert "min_instance_count = 0" in api and "max_instance_count = var.api_max_instances" in api
    assert "cpu_idle          = true" in api
    assert re.search(r'gcs \{\s+bucket\s+= google_storage_bucket\.snapshot\.name\s+read_only = true', api)
    assert "template[0].containers[0].image" in api
    # The search reads the snapshot bucket only, never the seed (the graph's dump and the lake).
    main = (DEPLOY / "main.tf").read_text(encoding="utf-8")
    api_grants = re.findall(r'resource "google_storage_bucket_iam_member" "api_\w+" \{\s+bucket = ([\w.]+)', main)
    assert api_grants == ["google_storage_bucket.snapshot.name"]


# ----------------------------------------------------------------------
# The updater VM: on demand, cheap, closed
# ----------------------------------------------------------------------


def test_the_updater_vm_is_spot_stopped_when_idle_and_serves_nothing():

    updater = (DEPLOY / "updater.tf").read_text(encoding="utf-8")

    assert 'provisioning_model          = "SPOT"' in updater and 'instance_termination_action = "STOP"' in updater
    assert 'type  = "pd-standard"' in updater
    # The one way in: SSH from Identity-Aware Proxy's range.
    assert re.findall(r"ports\s*=\s*\[([^\]]*)\]", updater) == ['"22"']
    assert '"35.235.240.0/20"' in updater
    assert re.search(r'startup-script = replace\(templatefile\(.*?\), "\\r", ""\)', updater, flags=re.DOTALL)
    # The schedule starts the VM, nothing more; and only that VM.
    assert "/instances/${google_compute_instance.updater.name}/start" in updater
    assert 'resource "google_compute_instance_iam_member" "scheduler_starts_updater"' in updater


def test_no_terraform_state_or_real_tfvars_of_the_universe_is_committable():

    ignored = (DEPLOY / ".gitignore").read_text(encoding="utf-8").split()

    for pattern in ("*.tfstate", "*.tfstate.*", "terraform.tfvars", ".terraform/"):
        assert pattern in ignored
