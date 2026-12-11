"""The login brake is per client address (D37): one client's wrong passwords never hold another's sign-in.

The address is the connection's, or behind trusted reverse proxies (MOONIE_REDIRECT_TRUSTED_PROXIES) the first one of
X-Forwarded-For, read from the right, that is not a trusted proxy. With no proxy trusted, the header is ignored, so a
client cannot dodge its brake, or brake another, by writing it. The brake doubles at each failure up to a cap, forgets
an address after a quiet while, and holds a bounded number of addresses.
"""

# The fixtures of test_app.py are imported, and every test names them as its arguments
# ruff: noqa: F811

import pytest
from test_app import PASSWORD, client, clock, csrf_of, env, flask_app, login  # noqa: F401

import app

ONE, TWO, THREE = "192.0.2.10", "192.0.2.20", "192.0.2.30"
PROXY = "198.51.100.7"


def from_address(flask_app, address):
    """A client of `flask_app` whose connection comes from `address`."""
    client = flask_app.test_client()
    client.environ_base["REMOTE_ADDR"] = address
    return client


def attempt(client, password, **headers):
    return client.post("/login", data={"password": password, "csrf": csrf_of(client)}, headers=headers)


# --- Per address ---


def test_one_clients_failures_do_not_brake_another_address(flask_app, clock):
    noisy, admin = from_address(flask_app, ONE), from_address(flask_app, TWO)
    assert attempt(noisy, "nope").status_code == 401
    assert attempt(noisy, "nope").status_code == 429
    assert attempt(admin, PASSWORD).status_code == 302


def test_every_app_of_the_process_shares_one_brake_per_address(env, clock):
    first = from_address(app.create_app(env), ONE)
    second = from_address(app.create_app(env), ONE)
    other = from_address(app.create_app(env), TWO)
    assert attempt(first, "nope").status_code == 401
    assert attempt(second, PASSWORD).status_code == 429
    assert attempt(other, PASSWORD).status_code == 302


def test_a_success_clears_its_own_address_only(flask_app, clock):
    one, two = from_address(flask_app, ONE), from_address(flask_app, TWO)
    assert attempt(two, "nope").status_code == 401
    clock[0] += 1
    assert attempt(one, "nope").status_code == 401
    clock[0] += 1
    assert attempt(one, PASSWORD).status_code == 302
    # TWO's count is still there: its next failure is held 2 s, not 1 s
    clock[0] += 1
    assert attempt(two, "nope").status_code == 401
    clock[0] += 1.5
    assert attempt(two, PASSWORD).status_code == 429


def test_the_settings_password_check_is_braked_per_address(flask_app, clock):
    admin = from_address(flask_app, ONE)
    csrf = login(admin)
    headers = {"X-CSRF-Token": csrf, "Sec-Fetch-Site": "same-origin"}
    body = {"password": "wrong", "new_password": "a much longer new password"}
    assert admin.post("/api/settings/password", json=body, headers=headers).status_code == 400
    assert admin.post("/api/settings/password", json=body, headers=headers).status_code == 429
    # Another address signs in meanwhile
    assert attempt(from_address(flask_app, TWO), PASSWORD).status_code == 302


# --- The delay doubles, up to a cap, and the 429 says how long ---


def test_the_delay_doubles_at_each_failure_up_to_the_cap(flask_app, clock):
    client = from_address(flask_app, ONE)
    expected = [1, 2, 4, 8, 16, 32, 60, 60]
    for seconds in expected:
        assert attempt(client, "nope").status_code == 401
        clock[0] += seconds - 0.01
        held = attempt(client, PASSWORD)
        assert held.status_code == 429
        assert held.headers["Retry-After"] == "1"
        clock[0] += 0.01
    assert attempt(client, PASSWORD).status_code == 302


def test_the_429_says_the_seconds_left(flask_app, clock):
    client = from_address(flask_app, ONE)
    for _ in range(3):
        attempt(client, "nope")
        clock[0] += 60
    attempt(client, "nope")  # the fourth failure: 8 s
    clock[0] += 2.5
    held = attempt(client, PASSWORD)
    assert held.status_code == 429 and held.headers["Retry-After"] == "6"
    assert "Try again in 6 s." in held.get_data(as_text=True)


def test_an_address_is_forgotten_after_a_quiet_while(flask_app, clock):
    client = from_address(flask_app, ONE)
    for _ in range(4):
        attempt(client, "nope")
        clock[0] += 60
    clock[0] += app.LOGIN_BRAKE_FORGET
    # Back to the first step: held 1 s
    assert attempt(client, "nope").status_code == 401
    clock[0] += 1
    assert attempt(client, PASSWORD).status_code == 302


# --- The client's address behind a reverse proxy ---


def test_a_forged_forwarded_for_is_ignored_with_no_trusted_proxy(flask_app, clock):
    noisy = from_address(flask_app, ONE)
    assert attempt(noisy, "nope").status_code == 401
    # Dodging the brake with a header of its own does not work
    assert attempt(noisy, PASSWORD, **{"X-Forwarded-For": TWO}).status_code == 429
    # Nor does braking another address with it
    clock[0] += 1
    assert attempt(noisy, "nope", **{"X-Forwarded-For": THREE}).status_code == 401
    assert attempt(from_address(flask_app, THREE), PASSWORD).status_code == 302


def test_behind_a_trusted_proxy_each_forwarded_client_has_its_own_brake(env, clock):
    flask_app = app.create_app(env | {"MOONIE_REDIRECT_TRUSTED_PROXIES": "198.51.100.0/24"})
    proxy = from_address(flask_app, PROXY)
    assert attempt(proxy, "nope", **{"X-Forwarded-For": ONE}).status_code == 401
    assert attempt(proxy, PASSWORD, **{"X-Forwarded-For": ONE}).status_code == 429
    assert attempt(proxy, PASSWORD, **{"X-Forwarded-For": TWO}).status_code == 302


def test_behind_a_trusted_proxy_the_clients_own_entries_are_ignored(env, clock):
    flask_app = app.create_app(env | {"MOONIE_REDIRECT_TRUSTED_PROXIES": PROXY})
    proxy = from_address(flask_app, PROXY)
    # The proxy appends the address it saw (ONE) to what the client sent: the client's part is never read
    assert attempt(proxy, "nope", **{"X-Forwarded-For": f"{TWO}, {ONE}"}).status_code == 401
    assert attempt(proxy, PASSWORD, **{"X-Forwarded-For": f"{THREE}, {ONE}"}).status_code == 429
    assert attempt(proxy, PASSWORD, **{"X-Forwarded-For": TWO}).status_code == 302


def test_an_untrusted_peer_cannot_use_the_header_even_when_a_proxy_is_trusted(env, clock):
    flask_app = app.create_app(env | {"MOONIE_REDIRECT_TRUSTED_PROXIES": PROXY})
    direct = from_address(flask_app, ONE)
    assert attempt(direct, "nope").status_code == 401
    assert attempt(direct, PASSWORD, **{"X-Forwarded-For": TWO}).status_code == 429


@pytest.mark.parametrize(
    ("remote", "forwarded", "trusted", "expected"),
    [
        (ONE, "", "", ONE),
        (ONE, TWO, "", ONE),
        (PROXY, TWO, "", PROXY),
        (PROXY, TWO, PROXY, TWO),
        (PROXY, f"{THREE}, {TWO}", PROXY, TWO),
        # Two trusted hops: the first untrusted address from the right
        (PROXY, f"{THREE}, {TWO}, 198.51.100.8", "198.51.100.0/24", TWO),
        # Every hop trusted: the leftmost
        (PROXY, "198.51.100.9, 198.51.100.8", "198.51.100.0/24", "198.51.100.9"),
        # A malformed hop stops the walk at the last trusted address
        (PROXY, f"{TWO}, not-an-address", PROXY, PROXY),
        (PROXY, "", PROXY, PROXY),
        ("2001:db8::7", "2001:db8:1::5", "2001:db8::/64", "2001:db8:1::5"),
    ],
)
def test_the_client_address(remote, forwarded, trusted, expected):
    assert app.client_address(remote, [forwarded] if forwarded else [], app.trusted_proxies(trusted)) == expected


def test_several_forwarded_headers_read_as_one_list():
    trusted = app.trusted_proxies(PROXY)
    assert app.client_address(PROXY, [THREE, TWO], trusted) == TWO


@pytest.mark.parametrize("value", ["nope", "192.0.2.0/33", "192.0.2.1/24/1", "300.1.1.1"])
def test_a_malformed_trusted_proxy_list_stops_the_start(env, value):
    with pytest.raises(SystemExit, match="MOONIE_REDIRECT_TRUSTED_PROXIES"):
        app.create_app(env | {"MOONIE_REDIRECT_TRUSTED_PROXIES": value})


def test_the_trusted_proxies_take_commas_and_spaces():
    networks = app.trusted_proxies(" 198.51.100.0/24,192.0.2.1  2001:db8::/32 ")
    assert [str(n) for n in networks] == ["198.51.100.0/24", "192.0.2.1/32", "2001:db8::/32"]
    assert app.trusted_proxies("") == () and app.trusted_proxies(None) == ()


# --- What the brake keeps ---


def test_ipv6_clients_of_one_64_share_a_brake():
    assert app.brake_key("2001:db8:1:2::5") == app.brake_key("2001:db8:1:2:ffff::9")
    assert app.brake_key("2001:db8:1:2::5") != app.brake_key("2001:db8:1:3::5")
    assert app.brake_key("::ffff:192.0.2.10") == app.brake_key(ONE) == ONE
    assert app.brake_key("") == ""


def test_a_flood_of_addresses_never_grows_the_brake_past_its_size(clock):
    brake = app.LoginBrake(size=16)
    for n in range(1000):
        assert brake.claim(f"203.0.113.{n % 250}/{n}") is not None
    assert len(brake) == 16


def test_the_oldest_address_goes_first_when_the_brake_is_full(clock):
    brake = app.LoginBrake(size=2)
    brake.claim(ONE)
    clock[0] += 0.1
    brake.claim(TWO)
    clock[0] += 0.1
    brake.claim(THREE)
    assert brake.claim(ONE) is not None  # forgotten, so not held
    assert brake.claim(THREE) is None


def test_forgotten_addresses_leave_the_brake(clock):
    brake = app.LoginBrake()
    brake.claim(ONE)
    brake.claim(TWO)
    clock[0] += app.LOGIN_BRAKE_FORGET
    brake.claim(THREE)
    assert len(brake) == 1


def test_the_settings_say_the_brake_steps(client):
    login(client)
    answer = client.get("/api/settings/security").get_json()
    assert answer["login_brake_seconds"] == 1 and answer["login_brake_max_seconds"] == 60
