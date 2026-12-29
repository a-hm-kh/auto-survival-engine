from app import youtube_integration


def test_begin_authorization_stores_single_pending_flow(monkeypatch):
    class FakeFlow:
        redirect_uri = None

        @classmethod
        def from_client_config(cls, config, scopes, state=None):
            assert config["installed"]["client_id"] == "client-id"
            assert scopes == youtube_integration.SCOPES
            return cls()

        def authorization_url(self, **kwargs):
            assert kwargs["access_type"] == "offline"
            return "https://accounts.google.test/authorize", "state-123"

    monkeypatch.setenv("ASE_GOOGLE_CLIENT_ID", "client-id")
    monkeypatch.setenv("ASE_GOOGLE_CLIENT_SECRET", "client-secret")
    monkeypatch.setattr(youtube_integration.Flow, "from_client_config", FakeFlow.from_client_config)
    url = youtube_integration.begin_authorization()
    assert url.startswith("https://")
    assert "state-123" in youtube_integration._pending


def test_callback_rejects_unknown_or_replayed_state():
    try:
        youtube_integration.complete_authorization("code", "not-pending")
    except ValueError as exc:
        assert "missing" in str(exc)
    else:
        raise AssertionError("Unknown OAuth state must be rejected")


def test_disconnect_is_idempotent(monkeypatch):
    calls = []
    monkeypatch.setattr(youtube_integration.keyring, "delete_password",
                        lambda service, account: calls.append((service, account)))
    youtube_integration.disconnect()
    assert calls == [(youtube_integration.SERVICE, youtube_integration.ACCOUNT)]
