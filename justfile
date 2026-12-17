# moonie-redirect: every recipe runs in the pinned Python image, the same on macOS, Linux and Windows.

python_image := "python:3.13.18-slim@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90"
image := "moonie-redirect:local"
# What the store key recipes run on: the secrets folder (MOONIE_REDIRECT_SECRETS_DIR, else ./secrets), the data volume
# compose made, and the image compose runs, as compose itself resolves it from MOONIE_REDIRECT_IMAGE (the shell's, else
# .env's) and compose.yml's default (D42). A recipe line that starts with with_compose_image has it in "$image", and
# stops when compose resolves none; the public address only stands in when neither the shell nor .env gives one
with_compose_image := 'set -- $(MOONIE_REDIRECT_PUBLIC_BASE_URL="${MOONIE_REDIRECT_PUBLIC_BASE_URL:-http://image.invalid}" docker compose config --images moonie); image="${1:-}"; [ -n "$image" ] || { echo "error: docker compose resolves no image for the moonie service: nothing was run" >&2; exit 1; };'
secrets_dir := env("MOONIE_REDIRECT_SECRETS_DIR", justfile_directory() / "secrets")
data_volume := "moonie-redirect_data"
in_python := "docker run --rm -v \"" + justfile_directory() + "\":/src -w /src -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 " + python_image + " sh -c"
# The front's tests run under this Node, pinned by tag and digest (multi-platform index)
node_image := "node:22.21.1-slim@sha256:25b3eb23a00590b7499f2a2ce939322727fcce1b15fdd69754fcd09536a3ae2c"
# The goldens are captured in this Chromium, pinned by tag and digest, on one platform, linux/arm64
playwright_image := "mcr.microsoft.com/playwright/python:v1.52.0-noble@sha256:a1d2b48b65f41f34e5e1d7690f385f1376397b7208691cba359e4078edbf86cb"
platform := "linux/arm64"
# compose.yml is checked by this Docker Compose, pinned by tag and digest (multi-platform index)
compose_image := "docker:27.5.1-cli@sha256:851f91d241214e7c6db86513b270d58776379aacc5eb9c4a87e5b47115e3065c"
# The linter of the GitHub Actions workflows, pinned by tag and digest; its image ships ShellCheck too
actionlint_image := "rhysd/actionlint:1.7.12@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667"
in_browser := "docker run --rm --platform " + platform + " -v \"" + justfile_directory() + "\":/src -w /src -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/tmp/deps " + playwright_image + " sh -c"
# The app's packages and the harness's, then the harness: what every goldens recipe starts with
harness := "pip install -q --no-deps --target /tmp/deps -r requirements.txt -r tests/ui/requirements.txt && python tests/ui/screenshots.py"

# SiteLuna's guide checker, vendored byte for byte in tools/guide_check.py (D31), pins this Markdown
markdown_pin := "markdown==3.11.2"
# The words no guide may hold are private: read from the file GUIDE_CHECK_PRIVATE_WORDS_FILE names, else from the
# git-ignored .guide-check-private-words; without either the checker says that check did not run
private_words_file := env("GUIDE_CHECK_PRIVATE_WORDS_FILE", justfile_directory() / ".guide-check-private-words")
private_words_found := path_exists(private_words_file)
private_words_mount := if private_words_found == "true" { "-v \"" + absolute_path(private_words_file) + "\":/run/guide-check-private-words:ro" } else { "" }
private_words_option := if private_words_found == "true" { "--private-words /run/guide-check-private-words" } else { "" }

# List the recipes
default:
    @just --list

# Run the tests
test:
    {{in_python}} "pip install -q -r requirements-dev.txt && pytest"

# Lint and check the formatting
lint:
    {{in_python}} "pip install -q -r requirements-dev.txt && ruff check . && ruff format --check ."

# Format the code
format:
    {{in_python}} "pip install -q -r requirements-dev.txt && ruff format . && ruff check --fix ."

# Check the guide in wiki/guide against SiteLuna's format with its vendored checker, modifying nothing
guide-check:
    @docker run --rm -v "{{justfile_directory()}}":/src:ro {{private_words_mount}} -w /src -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -e PYTHONDONTWRITEBYTECODE=1 {{python_image}} sh -c "pip install -q {{markdown_pin}} && python tools/guide_check.py wiki/guide --repo Moonie-Redirect {{private_words_option}}"

# Check that both modes deploy with plain Docker Compose, from the defaults of .env.example: LAN mode (compose.yml) with only the public address, publishing 8080; proxy mode (compose.proxy.yml over it) with the proxy's host and its trusted address too, publishing nothing, and refused without that address
compose-check:
    docker run --rm -v "{{justfile_directory()}}":/src:ro -w /src -e MOONIE_REDIRECT_PUBLIC_BASE_URL=http://192.0.2.10:8080 {{compose_image}} sh -c 'docker compose --env-file .env.example config --quiet && docker compose --env-file .env.example config | grep -q "published: \"8080\""'
    docker run --rm -v "{{justfile_directory()}}":/src:ro -w /src -e MOONIE_REDIRECT_PUBLIC_BASE_URL=https://redirect.example.test -e MOONIE_REDIRECT_HOST=redirect.example.test -e MOONIE_REDIRECT_TRUSTED_PROXIES=198.51.100.7 {{compose_image}} sh -c 'docker compose --env-file .env.example -f compose.yml -f compose.proxy.yml config --quiet && ! docker compose --env-file .env.example -f compose.yml -f compose.proxy.yml config | grep -q "published:"'
    docker run --rm -v "{{justfile_directory()}}":/src:ro -w /src -e MOONIE_REDIRECT_PUBLIC_BASE_URL=https://redirect.example.test -e MOONIE_REDIRECT_HOST=redirect.example.test {{compose_image}} sh -c '! docker compose --env-file .env.example -f compose.yml -f compose.proxy.yml config --quiet 2>/dev/null'

# Run the tests of the front's logic (static/ui) under Node
test-js:
    docker run --rm -v "{{justfile_directory()}}":/src -w /src {{node_image}} sh -c "node --test tests/js/*.test.mjs"

# Capture the goldens into tests/goldens: every walk, or the ones named (frame links nanourls qrcodes address settings settings-cloudflare updates); the guide's screenshots follow
goldens *WALKS:
    {{in_browser}} "{{harness}} --out tests/goldens {{WALKS}} && python tools/guide_images.py copy"

# Copy the guide's screenshots from tests/goldens into wiki/guide/img, as tools/guide_images.py maps them
guide-images:
    {{in_python}} "python tools/guide_images.py copy"

# Check that each guide screenshot is its golden byte for byte, has a valid name and weight, and is shown in fr and en
guide-images-check:
    {{in_python}} "python tools/guide_images.py check"

# Capture every golden afresh and fail if one byte differs from tests/goldens (new, missing or changed)
goldens-check:
    {{in_browser}} "{{harness}} --out /tmp/goldens && python tests/ui/compare.py tests/goldens /tmp/goldens"

# Capture every golden twice and fail if the two runs differ by one byte
goldens-stability:
    {{in_browser}} "{{harness}} --out /tmp/first && python tests/ui/screenshots.py --out /tmp/second && python tests/ui/compare.py /tmp/first /tmp/second"

# Lint the GitHub Actions workflows (actionlint) and their scripts (ShellCheck)
lint-workflows:
    docker run --rm -v "{{justfile_directory()}}":/repo:ro -w /repo {{actionlint_image}}
    docker run --rm -v "{{justfile_directory()}}":/repo:ro -w /repo --entrypoint sh {{actionlint_image}} -c "shellcheck .github/scripts/*.sh"

# Check the guide's changelog pages against the git tags (tags read on the host, check run in the Python image)
changelog-check:
    @git --version > /dev/null 2>&1 || { echo "changelog-check: git is needed to read the tags" >&2; exit 1; }
    docker run --rm -v "{{justfile_directory()}}":/src:ro -w /src -e PYTHONDONTWRITEBYTECODE=1 -e CHANGELOG_TAGS="$(git tag --list)" {{python_image}} python tools/changelog_check.py

# The merge gate, the same on a workstation and on GitHub Actions (D39): lint, the workflows, check the guide, its changelog against the tags, its screenshots and compose.yml, test the app and the front, check the goldens
ci: lint lint-workflows guide-check changelog-check guide-images-check compose-check test test-js goldens-check

# Build the image
build:
    docker build -t {{image}} .

# Run the stack in LAN mode (compose.yml) with .env, building the image afresh
run:
    docker compose up -d --build

# Run the stack behind a reverse proxy (compose.proxy.yml over compose.yml) with .env, building the image afresh
run-proxy:
    docker compose -f compose.yml -f compose.proxy.yml up -d --build

# Re-pin requirements*.txt to the latest versions (needs uv on the host)
lock:
    uv pip compile --quiet --python-version 3.13 --no-annotate --no-header --upgrade requirements.in -o requirements.txt
    uv pip compile --quiet --python-version 3.13 --no-annotate --no-header --upgrade requirements-dev.in -o requirements-dev.txt

# Print a new store key (64 hex characters): just store-key > secrets/store_key
store-key:
    @{{in_python}} "python -c 'import secrets; print(secrets.token_hex(32))'"

# Move the store.key the app drew in the data volume of an older install to the store_key secret file, then out of the volume, in the image compose runs (D38, D42): just store-key-migrate [secrets folder] [volume]
store-key-migrate dir=secrets_dir volume=data_volume:
    {{with_compose_image}} docker run --rm --user 0 --network none --mount "type=bind,source={{absolute_path(dir)}},target=/keys" --mount "type=volume,source={{volume}},target=/data" "$image" python app.py store-key-migrate /keys/store_key

# Seal the stored secrets again under a new store key, the stack stopped meanwhile; the key before it is kept as store_key.old, or store_key.old.N when that one exists (D38, D42): just store-key-rotate [secrets folder]
store-key-rotate dir=secrets_dir:
    {{with_compose_image}} docker run --rm --user 0 --network none --mount "type=bind,source={{absolute_path(dir)}},target=/keys" "$image" python app.py store-key-new /keys
    docker compose stop moonie
    docker compose run --rm --no-deps -v "{{absolute_path(dir)}}/store_key.new:/run/new_store_key:ro" moonie python app.py store-key-rotate /run/new_store_key
    {{with_compose_image}} docker run --rm --user 0 --network none --mount "type=bind,source={{absolute_path(dir)}},target=/keys" "$image" python app.py store-key-swap /keys
    docker compose start moonie

# In the running stack, drop the password set in Settings and end every session: the password file counts again
reset-password:
    docker compose exec moonie python app.py reset-password

# Copy the links of a 7.0.1 database (stopped cleanly, copied out, readable by uid 10001): just import-v7 path/to/moonie.db
import-v7 db:
    docker compose run --rm --no-deps -v "{{absolute_path(db)}}:/import/moonie.db:ro" moonie python app.py import-v7 /import/moonie.db
