from fastapi.testclient import TestClient

from api.server import app

client = TestClient(app)


def test_home_page_loads():
    r = client.get("/")
    assert r.status_code == 200 and "Poker Probability Coach" in r.text


def test_equity_endpoint_flop():
    r = client.post("/api/equity", json={"hero": ["Ah", "Kh"], "villain": ["Qs", "Qd"], "board": ["7h", "2h", "9c"]})
    body = r.json()
    assert body["method"] == "exact"
    assert abs(body["equity"][0] - 536 / 990) < 1e-9
    assert body["outs"]["count"] == 15
    assert len(body["improving"]["Flush"].split()) == 9


def test_equity_endpoint_rejects_duplicates():
    r = client.post("/api/equity", json={"hero": ["Ah", "Ah"], "villain": ["Qs", "Qd"]})
    assert r.status_code == 400


def test_trainer_spot_is_consistent():
    s = client.get("/api/trainer/spot", params={"seed": 3}).json()
    a = s["answer"]
    assert abs(a["pot_odds"] - s["bet"] / (s["pot"] + s["bet"])) < 1e-9
    assert (a["best"] == "call") == (a["equity"] > a["pot_odds"])


def test_play_a_full_leduc_hand():
    v = client.post("/api/leduc/new").json()
    for _ in range(10):
        if v["done"]:
            break
        v = client.post("/api/leduc/act", json={"table_id": v["table_id"], "action": "c"}).json()
    assert v["done"] and "result" in v and v["bot_card"] in "JQK"


def test_illegal_action_rejected():
    v = client.post("/api/leduc/new").json()
    r = client.post("/api/leduc/act", json={"table_id": v["table_id"], "action": "x"})
    assert r.status_code == 400


def test_kuhn_endpoint():
    r = client.get("/api/kuhn", params={"iterations": 2000}).json()
    assert abs(r["value"] - (-1 / 18)) < 0.01
