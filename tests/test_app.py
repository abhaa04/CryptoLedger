"""Exercise the five pages through Streamlit's own test runner."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core.tokenomics import parse_amount
from utils import storage

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_pages_and_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA", tmp_path)
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception and app.metric[0].value == "0 CLX"

    def page(title):
        app.radio[0].set_value(title).run()
        assert not app.exception and not app.error

    page("Wallets")
    for name in ("Alice", "Bob"):
        app.text_input[0].input(name)
        app.button[0].click().run()
        assert app.success
    _, wallets = storage.load_state(tmp_path)
    alice, bob = wallets
    page("Mining")
    app.button[0].click().run()
    assert app.success
    page("Transfer")
    app.selectbox[1].select(bob.address).run()
    app.text_input[0].input("10").run()
    assert "10.01 CLX" in app.markdown[-1].value
    app.button[0].click().run()
    assert app.success
    ledger, _ = storage.load_state(tmp_path)
    assert ledger.get_available_balance(alice.address) == parse_amount("39.99")
    tx_id = ledger.pending[0]["tx_id"]
    page("Mining")
    app.selectbox[0].select(bob.address)
    app.button[0].click().run()
    assert app.success
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception and app.metric[0].value == "100 CLX"
    page("Explorer")
    app.text_input[0].input(tx_id).run()
    assert len(app.expander) == 1
    app.button[0].click().run()
    assert app.success
    ledger, restored = storage.load_state(tmp_path)
    assert restored == wallets and not ledger.pending and len(ledger.blocks) == 3
    assert ledger.get_balance(bob.address) == parse_amount("60.01")
    assert ledger.get_balance(alice.address) == parse_amount("39.99")
