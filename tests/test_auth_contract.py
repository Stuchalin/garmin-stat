"""9.11 — контрактные тесты аутентификации против записанных фикстур.

Библиотека garminconnect замокана: проверяем поведение обёртки GarminClient
(первый логин, повторное использование токенов, авто-рефреш, MFA) без сети.
"""
import sys
import types

import pytest

from garmin_stat.garmin.client import GarminClient


class FakeGarmin:
    """Имитация garminconnect.Garmin 0.3.x: токены сохраняются внутри login(tokenstore),
    MFA запрашивается через prompt_mfa-колбэк, переданный в конструктор."""

    instances: list["FakeGarmin"] = []
    next_mfa = False

    def __init__(self, email=None, password=None, prompt_mfa=None, **kwargs):
        self.email = email
        self.password = password
        self.prompt_mfa = prompt_mfa
        self.login_args: list = []
        self.dumped = False
        self.mfa_code = None
        FakeGarmin.instances.append(self)

    def login(self, tokenstore=None):
        self.login_args.append(tokenstore)
        if self.password:
            # свежий вход по паролю: при необходимости запрашиваем MFA и сохраняем токены
            if FakeGarmin.next_mfa and self.prompt_mfa is not None:
                self.mfa_code = self.prompt_mfa()
            self.dumped = True
        # при наличии tokenstore без пароля — загрузка кэшированных токенов
        return (None, None)


@pytest.fixture
def fake_garminconnect(monkeypatch):
    FakeGarmin.instances = []
    FakeGarmin.next_mfa = False
    module = types.ModuleType("garminconnect")
    module.Garmin = FakeGarmin
    monkeypatch.setitem(sys.modules, "garminconnect", module)
    return FakeGarmin


def test_first_login_persists_tokens(fake_garminconnect, tmp_path):
    store = str(tmp_path / "tokens")
    GarminClient.login("e@example.com", "pw", tokenstore=store)
    inst = fake_garminconnect.instances[-1]
    assert inst.login_args == [store]  # login вызван с каталогом токенов
    assert inst.dumped is True         # токены сохранены библиотекой


def test_token_reuse_loads_store(fake_garminconnect, tmp_path):
    store = str(tmp_path / "tokens")
    GarminClient.from_tokens(store)
    inst = fake_garminconnect.instances[-1]
    assert inst.login_args == [store]  # загрузка кэша без пароля
    assert inst.password is None


def test_auto_refresh_via_login(fake_garminconnect, tmp_path):
    # from_tokens полагается на login(tokenstore), внутри которого происходит refresh
    store = str(tmp_path / "tokens")
    client = GarminClient.from_tokens(store)
    assert client is not None
    assert fake_garminconnect.instances[-1].login_args == [store]


def test_mfa_flow(fake_garminconnect, tmp_path):
    fake_garminconnect.next_mfa = True
    store = str(tmp_path / "tokens")
    GarminClient.login("e@example.com", "pw", tokenstore=store, mfa_callback=lambda: "999")
    inst = fake_garminconnect.instances[-1]
    assert inst.mfa_code == "999"  # prompt_mfa-колбэк вызван
    assert inst.dumped is True
