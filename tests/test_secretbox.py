"""The secrets the app must read back (D23): AES-256-GCM rows, the store key file (D38), the old layout with its key
beside the data, and the commands that move and rotate the key."""

import logging
import os
import pickle
import re
import subprocess
import sys

import pytest

import app

KEY = bytes(range(32))
OTHER = bytes(range(1, 33))
SECRET = "cf-secret-value-0123456789"


@pytest.fixture
def store(tmp_path):
    return app.Store(tmp_path / "data" / "redirect.db")


def test_a_sealed_value_opens_again(store):
    box = app.SecretBox(KEY)
    store.write_sealed(box, "cloudflare_token", SECRET)
    assert store.read_sealed(box, "cloudflare_token") == ("stored", SECRET)
    assert store.read_sealed(box, "webhook_secret") == ("missing", None)
    store.write_sealed(box, "cloudflare_token", "replaced")
    assert store.read_sealed(app.SecretBox(KEY), "cloudflare_token") == ("stored", "replaced")
    assert store.drop_sealed("cloudflare_token") and not store.drop_sealed("cloudflare_token")
    assert store.read_sealed(box, "cloudflare_token") == ("missing", None)


def test_every_seal_draws_its_own_nonce():
    box = app.SecretBox(KEY)
    first, second = box.seal("cloudflare_token", SECRET), box.seal("cloudflare_token", SECRET)
    assert first[0] == second[0] == box.key_id and len(first[0]) == 8
    assert first[1] != second[1] and first[2] != second[2] and len(first[1]) == 12


def test_a_value_moved_to_another_row_does_not_open():
    box = app.SecretBox(KEY)
    key_id, nonce, value = box.seal("cloudflare_token", SECRET)
    assert box.open("cloudflare_token", key_id, nonce, value) == SECRET
    assert box.open("webhook_secret", key_id, nonce, value) is None


def test_another_key_reads_unreadable_never_an_error(store):
    store.write_sealed(app.SecretBox(KEY), "webhook_secret", SECRET)
    other = app.SecretBox(OTHER)
    assert other.key_id != app.SecretBox(KEY).key_id
    assert store.read_sealed(other, "webhook_secret") == ("unreadable", None)


@pytest.mark.parametrize(
    "damage",
    [
        lambda row: (row[0], row[1], row[2][:-1] + bytes([row[2][-1] ^ 1])),  # one bit of the tag
        lambda row: (row[0], row[1][:-1] + bytes([row[1][-1] ^ 1]), row[2]),  # one bit of the nonce
        lambda row: (row[0], row[1][:8], row[2]),  # a short nonce
        lambda row: (row[0], "text", row[2]),  # a nonce of another type
        lambda row: (row[0], row[1], b""),  # nothing
    ],
)
def test_a_damaged_row_reads_unreadable(damage):
    box = app.SecretBox(KEY)
    assert box.open("cloudflare_token", *damage(box.seal("cloudflare_token", SECRET))) is None


def test_the_database_files_never_hold_the_value(store):
    store.write_sealed(app.SecretBox(KEY), "cloudflare_token", SECRET)
    folder = store.path.parent
    held = b"".join(path.read_bytes() for path in folder.iterdir() if path.is_file())
    assert SECRET.encode() not in held


def test_the_box_never_shows_its_key():
    box = app.SecretBox(KEY)
    assert KEY.hex() not in repr(box) and box.key_id in repr(box)
    with pytest.raises(TypeError):
        pickle.dumps(box)
    with pytest.raises(ValueError):
        app.SecretBox(KEY[:16])


# --- The store key ---


def test_the_key_file_is_read(tmp_path):
    (tmp_path / "store_key").write_text(KEY.hex().upper() + "\n")
    env = {"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "store_key")}
    assert app.store_key(env, tmp_path / "data") == KEY
    assert not (tmp_path / "data" / app.STORE_KEY_FILE).exists()


@pytest.mark.parametrize("content", ["", "abc", KEY.hex()[:-1], KEY.hex() + "0", "g" * 64, KEY.hex() + " x"])
def test_a_malformed_key_file_stops_the_start(tmp_path, content):
    (tmp_path / "store_key").write_text(content)
    with pytest.raises(SystemExit, match="64 hexadecimal"):
        app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "store_key")}, tmp_path)


def test_a_key_file_that_cannot_be_read_stops_the_start(tmp_path):
    with pytest.raises(SystemExit, match="cannot be read"):
        app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "absent")}, tmp_path)
    (tmp_path / "binary").write_bytes(b"\xff\xfe\xfa" * 30)
    with pytest.raises(SystemExit):
        app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "binary")}, tmp_path)


def legacy(data_dir, key=KEY):
    """The old layout: `store.key` beside the database, as the app drew it when no key file was set."""
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / app.STORE_KEY_FILE).write_text(key.hex() + "\n")
    return data_dir / app.STORE_KEY_FILE


def test_a_fresh_start_without_a_key_file_is_refused_and_draws_nothing(tmp_path):
    with pytest.raises(SystemExit, match="just store-key"):
        app.store_key({}, tmp_path / "data")
    assert not (tmp_path / "data" / app.STORE_KEY_FILE).exists()
    env = {"MOONIE_REDIRECT_DB": str(tmp_path / "data" / "redirect.db"), "MOONIE_REDIRECT_PUBLIC_BASE_URL": "http://x"}
    with pytest.raises(SystemExit, match="MOONIE_REDIRECT_STORE_KEY_FILE"):
        app.create_app(env)
    assert not [path for path in (tmp_path / "data").iterdir() if "store" in path.name]


def test_the_old_layout_still_opens_with_a_loud_warning(tmp_path, caplog):
    legacy(tmp_path)
    assert app.store_key({}, tmp_path) == KEY
    warned = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert any("just store-key-migrate" in record.message for record in warned)
    # It is read, never drawn again nor moved
    assert (tmp_path / app.STORE_KEY_FILE).read_text().strip() == KEY.hex()


def test_the_old_layout_opens_the_secrets_it_sealed(tmp_path):
    store = app.Store(tmp_path / "data" / "redirect.db")
    store.write_sealed(app.SecretBox(KEY), "webhook_secret", SECRET)
    legacy(tmp_path / "data")
    env = {"MOONIE_REDIRECT_DB": str(store.path), "MOONIE_REDIRECT_PUBLIC_BASE_URL": "https://go.example.test"}
    assert app.create_app(env).extensions["secrets"].read("webhook_secret") == SECRET


def test_an_old_key_that_is_a_directory_stops_the_start_cleanly(tmp_path):
    (tmp_path / app.STORE_KEY_FILE).mkdir()
    with pytest.raises(SystemExit, match="cannot be read"):
        app.store_key({}, tmp_path)


def test_an_old_key_that_cannot_be_read_stops_the_start_cleanly(tmp_path, monkeypatch):
    legacy(tmp_path)
    real = app.Path.read_text

    def refuse(self, *args, **kwargs):
        if self.name == app.STORE_KEY_FILE:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *args, **kwargs)

    # A mode change does not stop root in the test container, so the refusal is the one the OS would give
    monkeypatch.setattr(app.Path, "read_text", refuse)
    with pytest.raises(SystemExit, match="cannot be read"):
        app.store_key({}, tmp_path)


def test_a_damaged_old_key_stops_the_start(tmp_path):
    (tmp_path / app.STORE_KEY_FILE).write_text("short")
    with pytest.raises(SystemExit, match="damaged"):
        app.store_key({}, tmp_path)


def key_file(tmp_path, key=KEY):
    (tmp_path / "store_key").write_text(key.hex() + "\n")
    return {"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "store_key")}


def test_a_copy_of_the_key_file_left_in_the_volume_is_named(tmp_path, caplog):
    legacy(tmp_path / "data")
    assert app.store_key(key_file(tmp_path), tmp_path / "data") == KEY
    assert any("still in the data volume" in record.message for record in caplog.records)


def test_another_old_key_that_sealed_rows_stops_the_start(tmp_path):
    """The key file is new, but the rows are sealed with the old key in the volume: starting would leave them
    unreadable, and the next save would replace them."""
    legacy(tmp_path / "data", OTHER)
    sealed = {app.SecretBox(OTHER).key_id}
    with pytest.raises(SystemExit, match="store-key-migrate"):
        app.store_key(key_file(tmp_path), tmp_path / "data", sealed)
    assert (tmp_path / "data" / app.STORE_KEY_FILE).read_text().strip() == OTHER.hex()


def test_another_old_key_that_sealed_nothing_is_only_named(tmp_path, caplog):
    legacy(tmp_path / "data", OTHER)
    assert app.store_key(key_file(tmp_path), tmp_path / "data", {app.SecretBox(KEY).key_id}) == KEY
    assert any("unused" in record.message for record in caplog.records)


def test_the_app_checks_the_old_key_against_the_sealed_rows(tmp_path):
    store = app.Store(tmp_path / "data" / "redirect.db")
    store.write_sealed(app.SecretBox(OTHER), "webhook_secret", SECRET)
    legacy(tmp_path / "data", OTHER)
    env = key_file(tmp_path) | {
        "MOONIE_REDIRECT_DB": str(store.path),
        "MOONIE_REDIRECT_PUBLIC_BASE_URL": "https://go.example.test",
    }
    with pytest.raises(SystemExit, match="store-key-migrate"):
        app.create_app(env)


# --- Moving the old key out of the volume: `store-key-migrate` ---


def test_migrate_moves_the_old_key_to_the_secret_file(tmp_path, capsys):
    data, keys = tmp_path / "data", tmp_path / "keys"
    keys.mkdir()
    legacy(data)
    assert app.migrate_store_key(data, keys / "store_key") == "moved"
    assert (keys / "store_key").read_text().strip() == KEY.hex()
    assert not (data / app.STORE_KEY_FILE).exists()
    # The app then starts on the secret file, with no copy left behind
    assert app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(keys / "store_key")}, data) == KEY
    assert not [path for path in keys.iterdir() if path.name.endswith(".tmp")]


@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX only; Windows keeps its own ACLs")
def test_the_moved_key_is_read_only_for_its_owner(tmp_path):
    legacy(tmp_path / "data")
    app.migrate_store_key(tmp_path / "data", tmp_path / "store_key")
    assert (tmp_path / "store_key").stat().st_mode & 0o777 == 0o400


def test_migrate_never_overwrites_another_key(tmp_path):
    legacy(tmp_path / "data")
    (tmp_path / "store_key").write_text(OTHER.hex() + "\n")
    with pytest.raises(SystemExit, match="another key"):
        app.migrate_store_key(tmp_path / "data", tmp_path / "store_key")
    assert (tmp_path / "data" / app.STORE_KEY_FILE).read_text().strip() == KEY.hex()
    assert (tmp_path / "store_key").read_text().strip() == OTHER.hex()


def test_migrate_finishes_a_move_cut_short(tmp_path):
    legacy(tmp_path / "data")
    (tmp_path / "store_key").write_text(KEY.hex().upper() + "\n")
    assert app.migrate_store_key(tmp_path / "data", tmp_path / "store_key") == "moved"
    assert not (tmp_path / "data" / app.STORE_KEY_FILE).exists()


def test_migrate_with_nothing_to_move(tmp_path):
    (tmp_path / "store_key").write_text(KEY.hex() + "\n")
    assert app.migrate_store_key(tmp_path / "data", tmp_path / "store_key") == "nothing"
    with pytest.raises(SystemExit, match="no store.key"):
        app.migrate_store_key(tmp_path / "data", tmp_path / "absent")


def test_migrate_keeps_a_damaged_old_key_where_it_is(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / app.STORE_KEY_FILE).write_text("short")
    with pytest.raises(SystemExit, match="damaged"):
        app.migrate_store_key(tmp_path / "data", tmp_path / "store_key")
    assert (tmp_path / "data" / app.STORE_KEY_FILE).exists() and not (tmp_path / "store_key").exists()


def test_migrate_keeps_the_old_key_when_the_copy_does_not_read_back(tmp_path, monkeypatch):
    legacy(tmp_path / "data")
    real = app.Path.read_text

    def garbled(self, *args, **kwargs):
        return "0" * 64 if self.name == "store_key" else real(self, *args, **kwargs)

    monkeypatch.setattr(app.Path, "read_text", garbled)
    with pytest.raises(SystemExit):
        app.migrate_store_key(tmp_path / "data", tmp_path / "store_key")
    assert (tmp_path / "data" / app.STORE_KEY_FILE).exists()


def test_the_migrate_command(tmp_path, monkeypatch, capsys):
    legacy(tmp_path / "data")
    monkeypatch.setenv("MOONIE_REDIRECT_DB", str(tmp_path / "data" / "redirect.db"))
    assert app.main(["app.py", "store-key-migrate", str(tmp_path / "store_key")]) == 0
    assert "moved" in capsys.readouterr().out
    assert app.main(["app.py", "store-key-migrate"]) == 2


# --- A new key: `store-key-new`, `store-key-rotate`, `store-key-swap` ---


def test_rotate_reseals_every_row_under_the_new_key(tmp_path):
    store = app.Store(tmp_path / "redirect.db")
    old, new = app.SecretBox(KEY), app.SecretBox(OTHER)
    store.write_sealed(old, "webhook_secret", SECRET)
    store.write_sealed(old, "cloudflare_token", "cf")
    assert store.reseal(old, new) == {"resealed": 2, "already": 0, "unreadable": 0}
    assert store.read_sealed(new, "webhook_secret") == ("stored", SECRET)
    assert store.read_sealed(new, "cloudflare_token") == ("stored", "cf")
    assert store.read_sealed(old, "webhook_secret") == ("unreadable", None)
    # Run again, as after a cut: nothing left to do
    assert store.reseal(old, new) == {"resealed": 0, "already": 2, "unreadable": 0}


def test_rotate_leaves_a_row_no_key_opens_as_it_is(tmp_path):
    store = app.Store(tmp_path / "redirect.db")
    third = app.SecretBox(bytes(range(2, 34)))
    store.write_sealed(third, "webhook_secret", SECRET)
    store.write_sealed(app.SecretBox(KEY), "cloudflare_token", "cf")
    assert store.reseal(app.SecretBox(KEY), app.SecretBox(OTHER)) == {"resealed": 1, "already": 0, "unreadable": 1}
    assert store.read_sealed(third, "webhook_secret") == ("stored", SECRET)


def test_rotate_is_one_transaction(tmp_path, monkeypatch):
    store = app.Store(tmp_path / "redirect.db")
    old, new = app.SecretBox(KEY), app.SecretBox(OTHER)
    store.write_sealed(old, "cloudflare_token", "cf")
    store.write_sealed(old, "webhook_secret", SECRET)
    calls = []
    real = app.SecretBox.seal

    def failing(self, name, text):
        calls.append(name)
        if len(calls) == 2:
            raise OSError("cut")
        return real(self, name, text)

    monkeypatch.setattr(app.SecretBox, "seal", failing)
    with pytest.raises(OSError):
        store.reseal(old, new)
    assert store.read_sealed(old, "cloudflare_token") == ("stored", "cf")
    assert store.read_sealed(old, "webhook_secret") == ("stored", SECRET)


def test_the_rotation_commands_end_on_the_new_key(tmp_path, monkeypatch, capsys):
    keys = tmp_path / "keys"
    keys.mkdir()
    (keys / "store_key").write_text(KEY.hex() + "\n")
    db = tmp_path / "data" / "redirect.db"
    app.Store(db).write_sealed(app.SecretBox(KEY), "webhook_secret", SECRET)
    monkeypatch.setenv("MOONIE_REDIRECT_DB", str(db))
    monkeypatch.setenv("MOONIE_REDIRECT_STORE_KEY_FILE", str(keys / "store_key"))
    assert app.main(["app.py", "store-key-new", str(keys)]) == 0
    drawn = (keys / "store_key.new").read_text()
    # Drawn once: a run again after a cut keeps the key the rows may already be sealed with
    assert app.main(["app.py", "store-key-new", str(keys)]) == 0
    assert (keys / "store_key.new").read_text() == drawn
    assert app.main(["app.py", "store-key-rotate", str(keys / "store_key.new")]) == 0
    assert "resealed 1" in capsys.readouterr().out
    assert app.main(["app.py", "store-key-rotate", str(keys / "store_key.new")]) == 0
    assert app.main(["app.py", "store-key-swap", str(keys)]) == 0
    assert (keys / "store_key").read_text() == drawn and (keys / "store_key.old").read_text().strip() == KEY.hex()
    assert not (keys / "store_key.new").exists()
    new = app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(keys / "store_key")}, db.parent)
    assert app.Store(db).read_sealed(app.SecretBox(new), "webhook_secret") == ("stored", SECRET)
    # Nothing left to swap
    assert app.main(["app.py", "store-key-swap", str(keys)]) == 0
    assert (keys / "store_key").read_text() == drawn


def test_rotate_refuses_a_malformed_new_key(tmp_path, monkeypatch):
    (tmp_path / "store_key").write_text(KEY.hex())
    (tmp_path / "new").write_text("short")
    monkeypatch.setenv("MOONIE_REDIRECT_DB", str(tmp_path / "data" / "redirect.db"))
    monkeypatch.setenv("MOONIE_REDIRECT_STORE_KEY_FILE", str(tmp_path / "store_key"))
    with pytest.raises(SystemExit, match="64 hexadecimal"):
        app.main(["app.py", "store-key-rotate", str(tmp_path / "new")])


def test_swap_refuses_a_malformed_new_key(tmp_path):
    (tmp_path / "store_key").write_text(KEY.hex())
    (tmp_path / "store_key.new").write_text("short")
    with pytest.raises(SystemExit, match="damaged"):
        app.main(["app.py", "store-key-swap", str(tmp_path)])
    assert (tmp_path / "store_key").read_text() == KEY.hex()


def test_the_app_seals_with_the_key_it_was_given(tmp_path):
    (tmp_path / "store_key").write_text(KEY.hex())
    env = {
        "MOONIE_REDIRECT_DB": str(tmp_path / "data" / "redirect.db"),
        "MOONIE_REDIRECT_PUBLIC_BASE_URL": "https://go.example.test",
        "MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "store_key"),
    }
    assert app.create_app(env).extensions["box"].key_id == app.SecretBox(KEY).key_id
    (tmp_path / "store_key").write_text("not a key")
    with pytest.raises(SystemExit):
        app.create_app(env)


def test_the_sealed_secrets_adapter_names_rows_by_name(store):
    secrets = app.SealedSecrets(store, app.SecretBox(KEY))
    assert secrets.state("webhook_secret") == "missing" and secrets.read("webhook_secret") is None
    secrets.write("webhook_secret", SECRET)
    assert secrets.state("webhook_secret") == "stored" and secrets.read("webhook_secret") == SECRET
    assert app.SealedSecrets(store, app.SecretBox(OTHER)).state("webhook_secret") == "unreadable"
    assert secrets.delete("webhook_secret") and secrets.state("webhook_secret") == "missing"


# --- The deployment: the recipe that draws the key, and the compose secret that brings it ---

ROOT = app.Path(__file__).resolve().parents[1]


def recipe(name: str) -> str:
    """The body of a justfile recipe, its lines joined."""
    lines = (ROOT / "justfile").read_text(encoding="utf-8").splitlines()
    start = lines.index(f"{name}:") + 1
    body = []
    for line in lines[start:]:
        if not line.startswith("    "):
            break
        body.append(line.strip())
    return "\n".join(body)


def test_the_store_key_recipe_draws_a_key_the_app_reads(tmp_path):
    code = re.search(r"python -c '([^']+)'", recipe("store-key")).group(1)
    drawn = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    (tmp_path / "store_key").write_text(drawn)
    key = app.store_key({"MOONIE_REDIRECT_STORE_KEY_FILE": str(tmp_path / "store_key")}, tmp_path / "data")
    assert len(key) == 32
    again = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert again != drawn


def test_compose_brings_the_store_key_as_a_secret_outside_the_volume():
    compose = (ROOT / "compose.yml").read_text(encoding="utf-8")
    assert "MOONIE_REDIRECT_STORE_KEY_FILE: /run/secrets/store_key" in compose
    assert "      - store_key\n" in compose
    assert "  store_key:\n    file: ${MOONIE_REDIRECT_SECRETS_DIR:-./secrets}/store_key\n" in compose


def test_the_reset_password_recipe_runs_the_command_in_the_stack():
    assert recipe("reset-password") == "docker compose exec moonie python app.py reset-password"


def headed_recipe(name: str) -> list[str]:
    """A recipe that takes parameters: its header, then its body's lines, stripped."""
    lines = (ROOT / "justfile").read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if re.match(rf"{re.escape(name)}( [^:]*)?:(?!=)", line))
    body = [lines[start]]
    for line in lines[start + 1 :]:
        if not line.startswith("    "):
            break
        body.append(line.strip())
    return body


def test_compose_store_key_lines_are_live_not_commented():
    """A fresh install starts only with the key file (D38), so compose.yml brings it by default."""
    live = [line.strip() for line in (ROOT / "compose.yml").read_text(encoding="utf-8").splitlines()]
    assert "MOONIE_REDIRECT_STORE_KEY_FILE: /run/secrets/store_key" in live
    assert "- store_key" in live and "store_key:" in live


def test_the_migrate_recipe_moves_the_key_from_the_volume_to_the_secrets_folder():
    header, *body = headed_recipe("store-key-migrate")
    assert len(body) == 1
    line = body[0]
    # A bind mount by --mount fails on a missing folder, where -v would make an empty one owned by root
    assert '--mount "type=bind,source={{absolute_path(dir)}},target=/keys"' in line
    assert '--mount "type=volume,source={{volume}},target=/data"' in line
    assert "--network none" in line and "--user 0" in line
    assert line.endswith("python app.py store-key-migrate /keys/store_key")


def test_the_rotate_recipe_draws_reseals_then_swaps_with_the_app_stopped():
    header, *body = headed_recipe("store-key-rotate")
    order = ["store-key-new", "stop", "store-key-rotate", "store-key-swap", "start"]
    assert [next(step for step in order if step in line) for line in body] == order
    assert body[2].startswith("docker compose run --rm --no-deps")
    assert body[2].endswith("python app.py store-key-rotate /run/new_store_key")


# --- A second rotation, and a swap cut short (D42) ---

THIRD = bytes(range(2, 34))


def keys_folder(tmp_path, current: bytes, new: bytes):
    keys = tmp_path / "keys"
    keys.mkdir(exist_ok=True)
    (keys / "store_key").write_text(current.hex() + "\n")
    (keys / "store_key.new").write_text(new.hex() + "\n")
    return keys


def test_a_second_rotation_keeps_every_older_key(tmp_path):
    keys = keys_folder(tmp_path, KEY, OTHER)
    assert app.swap_store_key(keys) == (True, keys / "store_key.old")
    (keys / "store_key.new").write_text(THIRD.hex() + "\n")
    # store_key.old still holds the first key, which backups taken before the first rotation need
    assert app.swap_store_key(keys) == (True, keys / "store_key.old.1")
    assert (keys / "store_key").read_text().strip() == THIRD.hex()
    assert (keys / "store_key.old").read_text().strip() == KEY.hex()
    assert (keys / "store_key.old.1").read_text().strip() == OTHER.hex()


def test_a_swap_cut_short_keeps_a_store_key_and_finishes_when_run_again(tmp_path, monkeypatch):
    keys = keys_folder(tmp_path, KEY, OTHER)
    real = os.replace

    def cut(*args):
        raise OSError("cut")

    monkeypatch.setattr(app.os, "replace", cut)
    with pytest.raises(OSError):
        app.swap_store_key(keys)
    # Never a moment without store_key: the app and the recipe still find the key the rows are sealed with
    assert (keys / "store_key").read_text().strip() == KEY.hex()
    monkeypatch.setattr(app.os, "replace", real)
    assert app.swap_store_key(keys) == (True, keys / "store_key.old")
    assert (keys / "store_key").read_text().strip() == OTHER.hex()
    assert (keys / "store_key.old").read_text().strip() == KEY.hex()
    assert sorted(p.name for p in keys.iterdir()) == ["store_key", "store_key.old"]


def test_a_swap_finishes_when_only_the_new_key_is_left(tmp_path):
    keys = keys_folder(tmp_path, KEY, OTHER)
    os.replace(keys / "store_key", keys / "store_key.old")
    assert app.swap_store_key(keys) == (True, None)
    assert (keys / "store_key").read_text().strip() == OTHER.hex()
    assert (keys / "store_key.old").read_text().strip() == KEY.hex()


def test_the_swap_command_names_the_key_kept(tmp_path, capsys):
    keys = keys_folder(tmp_path, KEY, OTHER)
    (keys / "store_key.old").write_text(THIRD.hex() + "\n")
    assert app.main(["app.py", "store-key-swap", str(keys)]) == 0
    out = capsys.readouterr().out
    assert "store_key.old.1" in out and "older backups" in out


# --- The store key recipes run the image compose resolves (D42) ---

JUSTFILE = (ROOT / "justfile").read_text(encoding="utf-8")


def just_string(name: str) -> str:
    """A raw string variable of the justfile, as `name := '...'`."""
    return re.search(rf"^{name} := '(.*)'$", JUSTFILE, re.MULTILINE).group(1)


def test_the_store_key_recipes_never_name_an_image_of_their_own():
    lines = headed_recipe("store-key-migrate")[1:] + headed_recipe("store-key-rotate")[1:]
    for line in lines:
        assert "moonie-redirect:local" not in line and "app_image" not in line
        if line.startswith("docker run"):
            raise AssertionError(f"a docker run without the image compose resolves: {line}")
    runs = [line for line in lines if "docker run" in line]
    assert len(runs) == 3
    for line in runs:
        assert line.startswith("{{with_compose_image}} docker run --rm --user 0 --network none")
        assert ' "$image" python app.py store-key-' in line
    assert not re.search(r"^app_image :=", JUSTFILE, re.MULTILINE)


def resolve(tmp_path, printed: str, status: int = 0) -> subprocess.CompletedProcess:
    """`with_compose_image` run by sh, with a fake docker that prints `printed` for `docker compose config`."""
    fake = tmp_path / "bin"
    fake.mkdir(exist_ok=True)
    (fake / "docker").write_text(f'#!/bin/sh\necho "$@" > "{tmp_path}/args"\nprintf "%s" "{printed}"\nexit {status}\n')
    (fake / "docker").chmod(0o755)
    env = {"PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "MOONIE_REDIRECT_IMAGE": ""}
    script = just_string("with_compose_image") + ' printf "%s" "$image"'
    return subprocess.run(["sh", "-cu", script], capture_output=True, text=True, env=env, cwd=tmp_path)


@pytest.mark.skipif(sys.platform == "win32", reason="the recipes' shell is sh; the fake docker is a sh script")
def test_the_recipes_run_the_image_compose_resolves(tmp_path):
    done = resolve(tmp_path, "ghcr.io/example/moonie-redirect:10.0.0\n")
    assert done.returncode == 0 and done.stdout == "ghcr.io/example/moonie-redirect:10.0.0"
    assert (tmp_path / "args").read_text().split() == ["compose", "config", "--images", "moonie"]


@pytest.mark.skipif(sys.platform == "win32", reason="the recipes' shell is sh; the fake docker is a sh script")
@pytest.mark.parametrize(("printed", "status"), [("", 0), ("", 1), ("  ", 0)])
def test_the_recipes_stop_when_compose_resolves_no_image(tmp_path, printed, status):
    done = resolve(tmp_path, printed, status)
    assert done.returncode != 0 and done.stdout == ""
    assert "no image" in done.stderr
