#!/usr/bin/env bash
#
# The photos' Modal app (imagegen/photo_app.py) from .env_global alone - no
# `modal setup`, no `modal secret create` (docs/decisions/photos.md).
#
#   ./scripts/photos.sh deploy                 PHOTO_MODEL's weights onto Modal on a CPU, then deploy
#                                              (once; again after changing photo_app.py)
#   ./scripts/photos.sh download sd35-medium   another model's weights, before choosing it on /photos
#   ./scripts/photos.sh try --prompt "..." [--model sd35-large-turbo] [--gpu L4]   one photo into imagegen/out/
#   ./scripts/photos.sh stop                   stop the deployed app (nothing runs idle anyway)
#   ./scripts/photos.sh check                  are the tokens set and accepted, the app deployed, the
#                                              model's terms accepted? Read-only, costs nothing
#
# Reads only these, from .env_global (else backend/.env), and prints none:
#   MODAL_TOKEN_ID, MODAL_TOKEN_SECRET  your Modal token (modal.com, Settings -> API Tokens)
#   HF_TOKEN                            Hugging Face read token: every model here is gated there
#   PHOTO_MODEL                         which weights `deploy` downloads (sd35-large by default)
#
# Models: sd35-large, sd35-large-turbo, sd35-medium, flux-dev, flux-schnell.
# `uvx` runs Modal's CLI without installing it; pinned to the backend's own
# client version (backend/pyproject.toml).

set -euo pipefail

cd "$(dirname "$0")/.."

FILES=(.env_global backend/.env)
MODAL="uvx modal@1.6.4"
APP=imagegen/photo_app.py

# The value of one key in the first of FILES that sets it, quotes and a
# trailing comment stripped; empty when none does.
value_of() {
    local file line
    for file in "${FILES[@]}"; do
        [[ -f "$file" ]] || continue
        line=$(grep -E "^[[:space:]]*$1[[:space:]]*=" "$file" | tail -n 1 || true)
        [[ -n "$line" ]] || continue
        line=${line#*=}
        line=$(printf '%s' "$line" | sed -e 's/[[:space:]]#.*$//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' \
            -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/")
        if [[ -n "$line" ]]; then
            printf '%s' "$line"
            return
        fi
    done
}

for key in MODAL_TOKEN_ID MODAL_TOKEN_SECRET HF_TOKEN PHOTO_MODEL; do
    value=$(value_of "$key")
    if [[ -n "$value" ]]; then
        export "$key=$value"
    fi
done

require() {
    local missing=()
    for key in "$@"; do
        [[ -n "${!key:-}" ]] || missing+=("$key")
    done
    if (( ${#missing[@]} )); then
        echo "Set ${missing[*]} in .env_global first." >&2
        if [[ " ${missing[*]} " == *" HF_TOKEN "* ]]; then
            echo "  HF_TOKEN: every model here is gated on Hugging Face. Free: an account, accept the terms on the" >&2
            echo "  model's page (https://huggingface.co/stabilityai/stable-diffusion-3.5-large for the default)," >&2
            echo "  then a read token at https://huggingface.co/settings/tokens" >&2
        fi
        exit 1
    fi
}

# A model's Hugging Face repository, from its id or the repository itself,
# in any case; fails for anything else.
repo_of() {
    case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
        sd35-large|stabilityai/stable-diffusion-3.5-large)             echo stabilityai/stable-diffusion-3.5-large ;;
        sd35-large-turbo|stabilityai/stable-diffusion-3.5-large-turbo) echo stabilityai/stable-diffusion-3.5-large-turbo ;;
        sd35-medium|stabilityai/stable-diffusion-3.5-medium)           echo stabilityai/stable-diffusion-3.5-medium ;;
        flux-dev|black-forest-labs/flux.1-dev)                         echo black-forest-labs/FLUX.1-dev ;;
        flux-schnell|black-forest-labs/flux.1-schnell)                 echo black-forest-labs/FLUX.1-schnell ;;
        *) return 1 ;;
    esac
}

# The HTTP status Hugging Face answers for a URL with HF_TOKEN. The token
# goes in a header from a file descriptor, never on the command line where
# `ps` would show it.
hf_status() {
    curl -s -o /dev/null -w '%{http_code}' --max-time 20 -L -H @<(printf 'Authorization: Bearer %s' "$HF_TOKEN") "$1" || true
}

# Before Modal starts anything. A model whose terms the token's account has
# not accepted failed only inside Modal's container, as a GatedRepoError
# traceback (2026-11-27, the first deploy); here it fails in a second,
# saying what to do. Anything but a clear "no" goes ahead.
require_terms() {
    local repo status
    if ! repo=$(repo_of "$1"); then
        echo "$1 is not one of sd35-large, sd35-large-turbo, sd35-medium, flux-dev, flux-schnell" >&2
        exit 1
    fi
    status=$(hf_status "https://huggingface.co/$repo/resolve/main/model_index.json")
    case "$status" in
        200) ;;
        401) echo "Hugging Face refused HF_TOKEN: make a new read token at https://huggingface.co/settings/tokens" >&2
             exit 1 ;;
        403) echo "Hugging Face has not given HF_TOKEN's account access to $repo yet." >&2
             echo "  Logged in as that account (./scripts/photos.sh check names it), open https://huggingface.co/$repo" >&2
             echo "  and accept the terms - approved at once - then run this again." >&2
             exit 1 ;;
        *)   echo "Could not ask Hugging Face about $repo (HTTP ${status:-none}); going ahead." >&2 ;;
    esac
}

command="${1:-deploy}"
shift || true

case "$command" in
    deploy)
        require MODAL_TOKEN_ID MODAL_TOKEN_SECRET HF_TOKEN
        model="${PHOTO_MODEL:-sd35-large}"
        require_terms "$model"
        echo "==> The $model weights into the Volume, on a CPU (once: 16-28 GB, 10-20 min the first time; seconds after)"
        $MODAL run "$APP::download" --model "$model"
        echo "==> Deploying $APP"
        $MODAL deploy "$APP"
        echo "Done. Run ./scripts/init_env.sh (or restart with ./scripts/dev.sh) so the backend has the Modal token, then paint on /photos."
        ;;
    download)
        require MODAL_TOKEN_ID MODAL_TOKEN_SECRET HF_TOKEN
        model="${1:-${PHOTO_MODEL:-sd35-large}}"
        require_terms "$model"
        $MODAL run "$APP::download" --model "$model"
        ;;
    try)
        require MODAL_TOKEN_ID MODAL_TOKEN_SECRET HF_TOKEN
        # photo_app.py's own default when --model is not given, not PHOTO_MODEL.
        model=sd35-large
        args=("$@")
        for ((i = 0; i < ${#args[@]}; i++)); do
            case "${args[i]}" in
                --model)   model="${args[i + 1]:-}" ;;
                --model=*) model="${args[i]#--model=}" ;;
            esac
        done
        require_terms "$model"
        $MODAL run "$APP" "$@"
        ;;
    stop)
        require MODAL_TOKEN_ID MODAL_TOKEN_SECRET
        $MODAL app stop inspiring-news-photos
        ;;
    check)
        # Every answer comes from the service the token is for, read-only:
        # Modal looks the app up (no container starts), Hugging Face says
        # whose token it is and whether it may read the model's files.
        # No value is printed.
        failed=0
        pass() { printf '  \033[32m✓\033[0m %s\n' "$1"; }
        fail() { printf '  \033[31m✗\033[0m %s\n' "$1"; failed=1; }

        echo "Values in .env_global (else backend/.env):"
        for key in MODAL_TOKEN_ID MODAL_TOKEN_SECRET HF_TOKEN; do
            if [[ -n "${!key:-}" ]]; then pass "$key is set"; else fail "$key is empty"; fi
        done
        [[ "${MODAL_TOKEN_ID:-}" == ak-* || -z "${MODAL_TOKEN_ID:-}" ]] || fail "MODAL_TOKEN_ID does not start with ak- (a Modal API token does; wk- is a proxy token, not this one)"
        [[ "${MODAL_TOKEN_SECRET:-}" == as-* || -z "${MODAL_TOKEN_SECRET:-}" ]] || fail "MODAL_TOKEN_SECRET does not start with as-"
        [[ "${HF_TOKEN:-}" == hf_* || -z "${HF_TOKEN:-}" ]] || fail "HF_TOKEN does not start with hf_"

        echo "Modal:"
        if [[ -n "${MODAL_TOKEN_ID:-}" && -n "${MODAL_TOKEN_SECRET:-}" ]]; then
            outcome=$(cd backend && uv run --quiet python -W ignore - <<'PY' 2>/dev/null || true
import os
import modal
import modal.exception
from src.services.photos.painter import APP_NAME, CLASS_NAME

client = modal.Client.from_credentials(os.environ["MODAL_TOKEN_ID"], os.environ["MODAL_TOKEN_SECRET"])
try:
    modal.Cls.from_name(APP_NAME, CLASS_NAME, client=client).hydrate()
    print("deployed")
except modal.exception.NotFoundError:
    print("not-deployed")
except modal.exception.AuthError:
    print("refused")
except Exception as exc:  # noqa: BLE001
    print(f"error {type(exc).__name__}")
PY
)
            case "$outcome" in
                deployed)     pass "the token is accepted, and the app is deployed" ;;
                not-deployed) pass "the token is accepted"; fail "the app is not deployed yet: ./scripts/photos.sh deploy" ;;
                refused)      fail "Modal refused the token: check MODAL_TOKEN_ID and MODAL_TOKEN_SECRET" ;;
                *)            fail "could not ask Modal (${outcome:-no answer}): is this machine online?" ;;
            esac
        else
            fail "not asked: the token is incomplete"
        fi

        echo "Hugging Face:"
        model="${PHOTO_MODEL:-sd35-large}"
        if repo=$(repo_of "$model"); then
            pass "PHOTO_MODEL is $repo"
        else
            repo=""
            fail "PHOTO_MODEL=$model is not one of sd35-large, sd35-large-turbo, sd35-medium, flux-dev, flux-schnell"
        fi
        if [[ -n "${HF_TOKEN:-}" ]]; then
            # The account's name, so terms accepted while logged in as
            # someone else are seen for what they are (2026-11-27: a valid
            # token, its account never given access). A username, not a secret.
            account=$(curl -s --max-time 20 -H @<(printf 'Authorization: Bearer %s' "$HF_TOKEN") https://huggingface.co/api/whoami-v2 \
                | python3 -I -c 'import json, sys; print(json.load(sys.stdin).get("name") or "")' 2>/dev/null || true)
            if [[ -n "$account" ]]; then pass "the token is valid, for the account $account"; else fail "Hugging Face refused the token"; fi
            if [[ -n "$repo" && -n "$account" ]]; then
                files=$(hf_status "https://huggingface.co/$repo/resolve/main/model_index.json")
                case "$files" in
                    200) pass "it may download $repo" ;;
                    403) fail "$account has not accepted the terms of $repo: logged in as $account, open https://huggingface.co/$repo and accept them" ;;
                    *)   fail "could not read $repo (HTTP $files)" ;;
                esac
            fi
        else
            fail "not asked: HF_TOKEN is empty"
        fi

        echo "The backend:"
        backend_id=$(grep -E '^MODAL_TOKEN_ID=.+' backend/.env 2>/dev/null | tail -1 | cut -d= -f2- || true)
        if [[ -z "${MODAL_TOKEN_ID:-}" ]]; then
            fail "not checked: no Modal token in .env_global yet"
        elif [[ -n "$backend_id" && "$backend_id" == "$MODAL_TOKEN_ID" ]]; then
            pass "backend/.env has the same Modal token"
        else
            fail "backend/.env does not have this Modal token yet: ./scripts/init_env.sh, then restart the backend"
        fi

        exit "$failed"
        ;;
    *)
        sed -n '3,21p' "$0" >&2
        exit 2
        ;;
esac
