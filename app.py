"""Local Streamlit interface. Keep private keys out of widget values."""
from decimal import Decimal

import pandas as pd
import streamlit as st

from core.blockchain import DIFFICULTY, Blockchain
from core.tokenomics import UNIT, block_reward, calculate_fee, parse_amount
from core.transaction import Transaction
from core.wallet import Wallet
from utils import storage


def clx(units: int) -> str:
    return f"{Decimal(units) / UNIT:,f} CLX"


def table(rows: list[dict]) -> None:
    if rows:
        st.dataframe([{"Type": tx["type"], "Amount": clx(tx["amount_units"]),
                       "Fee": clx(tx.get("fee_units", 0)), "From": tx.get("sender", "Protocol"),
                       "To": tx["recipient"], "Transaction ID": tx["tx_id"]}
                      for tx in rows], hide_index=True)
    else:
        st.caption("No transactions.")


def supply(chain: Blockchain) -> list[int]:
    """Count new issuance only. Miner fees already exist in circulation."""
    values = [0]
    for block in chain.blocks[1:]:
        values.append(values[-1] + block_reward(block.index, values[-1]))
    return values


def dashboard(chain: Blockchain, names: dict[str, str]) -> None:
    issued = supply(chain)
    confirmed = sum(len(b.transactions) - 1 for b in chain.blocks[1:])
    for metrics in [
        [("Circulating supply", clx(issued[-1])), ("Blocks mined", len(issued)-1),
         ("Local wallets", len(names))],
        [("Confirmed transfers", confirmed), ("Pending", len(chain.pending)), ("Chain", "Valid")],
    ]:
        for column, (title, value) in zip(st.columns(3), metrics):
            column.metric(title, value, border=True)
    left, right = st.columns(2)
    left.subheader("Supply by block")
    if len(issued) > 1:
        left.line_chart(pd.DataFrame({"CLX": [n / UNIT for n in issued]}), color="#078578")
    else:
        left.info("Create a wallet and mine the first block to issue CLX.")
    right.subheader("Local balances")
    if names:
        balances = {label: chain.get_balance(addr) / UNIT for addr, label in names.items()}
        right.bar_chart(pd.DataFrame({"CLX": balances}), color="#4762B8")
    else:
        right.info("Your wallets will appear here.")


def explorer(chain: Blockchain) -> None:
    if st.button("Validate chain"):
        valid, reason = chain.validate_chain()
        (st.success if valid else st.error)(reason)
    query = st.text_input("Block index or transaction ID").strip().lower()
    found = False
    for block in reversed(chain.blocks):
        if query and query != str(block.index) and not any(
                tx["tx_id"] == query for tx in block.transactions):
            continue
        found = True
        with st.expander(f"Block {block.index}  ·  {block.timestamp}", expanded=bool(query)):
            st.caption(f"Nonce {block.nonce}   ·   Difficulty {block.difficulty}")
            st.write("Block hash")
            st.code(block.hash, language=None)
            st.write("Previous hash")
            st.code(block.previous_hash, language=None)
            table(block.transactions)
            if block.transactions:
                st.json(block.transactions, expanded=False)
    if not found:
        st.info("No matching confirmed block.")


def main() -> None:
    st.set_page_config(page_title="CryptoLedger", layout="wide")
    st.sidebar.title("CryptoLedger")
    st.sidebar.caption("LOCAL SIMULATOR  /  CLX")
    page = st.sidebar.radio("Navigation", ["Dashboard", "Wallets", "Transfer", "Mining", "Explorer"])
    st.sidebar.warning("Demo keys are stored unencrypted. Never use real keys or funds. CLX has no monetary value.")
    st.title(page)
    try:
        chain, wallets = storage.load_state(storage.DATA)
    except (ValueError, OSError) as exc:
        st.error(f"Storage unavailable. Writes blocked. {exc}")
        return

    names = {w.address: f"{w.label} · {w.address[:8]}" for w in wallets}
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))

    def commit(message: str) -> None:
        storage.save_state(chain, wallets, storage.DATA)
        st.session_state.notice = message
        st.rerun()

    if page == "Dashboard":
        dashboard(chain, names)
    elif page == "Explorer":
        explorer(chain)
    elif page == "Wallets":
        with st.form("create", clear_on_submit=True):
            label = st.text_input("Wallet name", max_chars=48)
            if st.form_submit_button("Create wallet", type="primary"):
                wallets.append(Wallet.generate(label))
                commit("Wallet created. Copy its public address below.")
        if not wallets:
            st.info("Create your first demo wallet to start mining.")
        for wallet in wallets:
            with st.container(border=True):
                st.text(wallet.label)
                st.code(wallet.address, language=None)
                left, right = st.columns(2)
                left.metric("Confirmed", clx(chain.get_balance(wallet.address)))
                right.metric("Available", clx(chain.get_available_balance(wallet.address)))
    elif not wallets:
        st.info("Create a wallet on the Wallets page first.")
    elif page == "Mining":
        height = len(chain.blocks)
        reward = block_reward(height, supply(chain)[-1])
        a, b, c = st.columns(3)
        a.metric("Block reward", clx(reward))
        b.metric("Difficulty", DIFFICULTY)
        c.metric("Pending transfers", len(chain.pending))
        with st.form("mine"):
            miner = st.selectbox("Miner", list(names), format_func=names.get)
            st.caption("The miner receives the block reward plus pending fees.")
            if st.form_submit_button("Mine block", type="primary"):
                with st.spinner("Searching for a valid nonce…"):
                    stats = chain.mine_pending(miner)
                commit(f"Block {height} mined in {stats.attempts:,} attempts "
                       f"({stats.elapsed_seconds:.4f} s). Hash `{chain.blocks[-1].hash}`")
    else:
        sender = st.selectbox("Sender", list(names), format_func=names.get)
        st.caption(f"Available  ·  {clx(chain.get_available_balance(sender))}")
        choice = st.selectbox("Recipient", ["Paste address"] + [a for a in names if a != sender],
                              format_func=lambda a: names.get(a, a))
        recipient = st.text_input("Public address").strip() if choice == "Paste address" else choice
        text = st.text_input("Amount in CLX", placeholder="10.00")
        amount = 0
        if text:
            try:
                amount = parse_amount(text)
            except ValueError as exc:
                st.error(str(exc))
        with st.form("sign"):
            fee = calculate_fee(amount) if amount else 0
            st.write(f"Fee  ·  {clx(fee)}     |     Total debit  ·  {clx(amount + fee)}")
            if st.form_submit_button("Sign and queue", disabled=not amount, type="primary"):
                owner = next(w for w in wallets if w.address == sender)
                tx = Transaction.create_signed(owner, recipient, amount, chain.get_next_nonce(sender))
                chain.add_transaction(tx)
                commit(f"Transfer queued. Transaction ID `{tx.tx_id}`")
        st.subheader("Pending transfers")
        table(chain.pending)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        st.error(f"Action failed. {error}")
