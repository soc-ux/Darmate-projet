from app.tests.integration.test_properties import prop_body

API = "/api/v1"


def _user(client, email, role="SEEKER", first="Test", last="User"):
    r = client.post(
        f"{API}/auth/register",
        json={
            "email": email,
            "password": "Passw0rdOK",
            "first_name": first,
            "last_name": last,
            "roles": [role],
        },
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    login = client.post(f"{API}/auth/login", json={"email": email, "password": "Passw0rdOK"})
    assert login.status_code == 200, login.text
    return uid, {"Authorization": f"Bearer {login.json()['access_token']}"}


def _login_admin(client):
    login = client.post(f"{API}/auth/login", json={"email": "admin@test.tn", "password": "AdminPass123"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _setup_accepted_rental(client, city_id, category_id, price="800.00"):
    oid, owner = _user(client, "owner_pay@test.tn", role="OWNER", first="Sami", last="Owner")
    sid, seeker = _user(client, "seeker_pay@test.tn", role="SEEKER", first="Nour", last="Tenant")
    prop = client.post(
        f"{API}/properties",
        json=prop_body(city_id, category_id, price=price, publish=True),
        headers=owner,
    )
    assert prop.status_code == 201, prop.text
    pid = prop.json()["id"]
    rr = client.post(f"{API}/rental-requests", json={"property_id": pid, "message": "Je souhaite louer"}, headers=seeker)
    assert rr.status_code == 201, rr.text
    rid = rr.json()["id"]
    return oid, owner, sid, seeker, pid, rid


def test_payment_preview_init_verify_ticket_commission_and_history(client, city_id, category_id):
    oid, owner, sid, seeker, pid, rid = _setup_accepted_rental(client, city_id, category_id, price="1000.00")
    _, stranger = _user(client, "stranger@test.tn", role="SEEKER")

    # Avant acceptation par le propriétaire : visible dans sent (chercheur) et received (propriétaire)
    sent_list = client.get(f"{API}/rental-requests", params={"box": "sent"}, headers=seeker)
    assert sent_list.status_code == 200 and len(sent_list.json()) == 1
    assert float(sent_list.json()[0]["property_price"]) == 1000.0
    recv_list = client.get(f"{API}/rental-requests", params={"box": "received"}, headers=owner)
    assert recv_list.status_code == 200 and len(recv_list.json()) == 1
    assert recv_list.json()[0]["applicant_label"] == "Nour Tenant"

    # Avant acceptation par le propriétaire : init paiement refusé (409)
    assert client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker).status_code == 409

    # Acceptation par le propriétaire
    acc = client.patch(f"{API}/rental-requests/{rid}/status", json={"status": "ACCEPTED"}, headers=owner)
    assert acc.status_code == 200 and acc.json()["status"] == "ACCEPTED"

    # Le propriétaire ne peut pas payer sa propre annonce
    assert client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=owner).status_code == 403

    # Aperçu du paiement : 0 frais locataire, 5 % commission propriétaire
    prev = client.get(f"{API}/payments/preview/{rid}", headers=seeker)
    assert prev.status_code == 200, prev.text
    pv = prev.json()
    assert float(pv["rent_amount"]) == 1000.0
    assert float(pv["tenant_fee"]) == 0.0
    assert float(pv["total_amount"]) == 1000.0
    assert float(pv["commission_rate"]) == 0.05
    assert float(pv["platform_commission"]) == 50.0
    assert float(pv["owner_net_amount"]) == 950.0

    # Initialisation Konnect
    init_res = client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker)
    assert init_res.status_code == 201, init_res.text
    init_data = init_res.json()
    pay_id = init_data["payment"]["id"]
    ref = init_data["payment_ref"]
    assert init_data["payment"]["status"] == "PENDING"
    assert float(init_data["payment"]["total_amount"]) == 1000.0
    assert float(init_data["payment"]["tenant_fee"]) == 0.0
    assert float(init_data["payment"]["platform_commission"]) == 50.0
    assert float(init_data["payment"]["owner_net_amount"]) == 950.0

    # Ticket indisponible tant que non payé
    assert client.get(f"{API}/payments/{pay_id}/ticket", headers=seeker).status_code == 409

    # Simulation du paiement réussi côté Konnect Sandbox puis vérification
    sim = client.post(
        f"{API}/payments/sandbox/simulate",
        json={"payment_ref": ref, "action": "complete", "payment_method": "e-DINAR"},
        headers=seeker,
    )
    assert sim.status_code == 204

    ver = client.post(f"{API}/payments/verify", json={"payment_ref": ref}, headers=seeker)
    assert ver.status_code == 200, ver.text
    paid = ver.json()
    assert paid["status"] == "PAID"
    assert paid["payment_method"] == "e-DINAR"
    assert paid["ticket_number"] and paid["ticket_number"].startswith("DM-")
    assert paid["ticket_code"]

    # Idempotence : revérifier ne échoue pas
    ver2 = client.post(f"{API}/payments/verify", json={"payment_ref": ref}, headers=seeker)
    assert ver2.status_code == 200 and ver2.json()["ticket_number"] == paid["ticket_number"]

    # La location est automatiquement confirmée et le logement passe à RENTED
    assert client.get(f"{API}/rental-requests/{rid}", headers=seeker).json()["status"] == "CONFIRMED"
    assert client.get(f"{API}/rental-requests/{rid}", headers=seeker).json()["ticket_number"] == paid["ticket_number"]
    sent_after = client.get(f"{API}/rental-requests", params={"box": "sent"}, headers=seeker).json()
    recv_after = client.get(f"{API}/rental-requests", params={"box": "received"}, headers=owner).json()
    assert sent_after[0]["payment_id"] == pay_id and sent_after[0]["ticket_number"] == paid["ticket_number"]
    assert recv_after[0]["payment_id"] == pay_id and recv_after[0]["status"] == "CONFIRMED"
    assert client.get(f"{API}/properties/{pid}").json()["status"] == "RENTED"

    # Impossible de re-payer la même demande
    assert client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker).status_code == 409

    # Ticket JSON & HTML accessibles au locataire et au propriétaire, refusés à un tiers (IDOR)
    tkt = client.get(f"{API}/payments/{pay_id}/ticket", headers=seeker)
    assert tkt.status_code == 200 and tkt.json()["ticket_number"] == paid["ticket_number"]
    assert client.get(f"{API}/payments/{pay_id}/ticket", headers=owner).status_code == 200
    assert client.get(f"{API}/payments/{pay_id}/ticket", headers=stranger).status_code == 404

    html_res = client.get(f"{API}/payments/{pay_id}/ticket/html", headers=seeker)
    assert html_res.status_code == 200 and paid["ticket_number"] in html_res.text

    # Historique locataire et propriétaire
    seeker_hist = client.get(f"{API}/payments", headers=seeker).json()
    assert len(seeker_hist) == 1 and seeker_hist[0]["id"] == pay_id
    owner_hist = client.get(f"{API}/payments", params={"scope": "owner"}, headers=owner).json()
    assert len(owner_hist) == 1 and float(owner_hist[0]["owner_net_amount"]) == 950.0
    assert client.get(f"{API}/payments", headers=stranger).json() == []

    # Admin stats et journal d'audit des paiements (lecture seule, commission 5 %)
    assert client.get(f"{API}/admin/payments", headers=seeker).status_code == 403
    assert client.get(f"{API}/admin/payments", headers=owner).status_code == 403
    admin = _login_admin(client)
    stats = client.get(f"{API}/admin/stats", headers=admin).json()
    assert stats["paid_payments"] == 1
    assert stats["gross_payment_volume"] == 1000.0
    assert stats["platform_commission_total"] == 50.0
    admin_pays = client.get(f"{API}/admin/payments", headers=admin).json()
    assert admin_pays["total"] == 1
    item = admin_pays["items"][0]
    assert item["payer_email"] == "seeker_pay@test.tn"
    assert item["owner_email"] == "owner_pay@test.tn"
    assert item["ticket_number"] == paid["ticket_number"]
    assert client.get(f"{API}/admin/payments", params={"q": paid["ticket_number"]}, headers=admin).json()["total"] == 1
    assert client.get(f"{API}/admin/payments", params={"q": "owner_pay@test.tn"}, headers=admin).json()["total"] == 1
    assert client.get(f"{API}/admin/payments", params={"q": "inexistant"}, headers=admin).json()["total"] == 0
    assert client.get(f"{API}/admin/payments", params={"status": "FAILED"}, headers=admin).json()["total"] == 0


def test_payment_failure_allows_retry_and_webhook_confirms(client, city_id, category_id):
    oid, owner, sid, seeker, pid, rid = _setup_accepted_rental(client, city_id, category_id, price="600.00")
    _, seeker2 = _user(client, "seeker2_pay@test.tn", role="SEEKER")
    rr2 = client.post(f"{API}/rental-requests", json={"property_id": pid}, headers=seeker2)
    rid2 = rr2.json()["id"]

    client.patch(f"{API}/rental-requests/{rid}/status", json={"status": "ACCEPTED"}, headers=owner)

    # 1er essai échoue
    init1 = client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker).json()
    ref1 = init1["payment_ref"]
    client.post(f"{API}/payments/sandbox/simulate", json={"payment_ref": ref1, "action": "fail"}, headers=seeker)
    ver1 = client.post(f"{API}/payments/verify", json={"payment_ref": ref1, "failed": True}, headers=seeker).json()
    assert ver1["status"] == "FAILED"
    assert client.get(f"{API}/rental-requests/{rid}", headers=seeker).json()["status"] == "ACCEPTED"

    # 2e essai confirmé via le webhook Konnect
    init2 = client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker).json()
    ref2 = init2["payment_ref"]
    client.post(
        f"{API}/payments/sandbox/simulate",
        json={"payment_ref": ref2, "action": "complete", "payment_method": "wallet"},
        headers=seeker,
    )
    hook = client.get(f"{API}/payments/konnect/webhook", params={"payment_ref": ref2})
    assert hook.status_code == 200, hook.text
    assert hook.json()["status"] == "PAID"
    assert float(hook.json()["platform_commission"]) == 30.0
    assert float(hook.json()["owner_net_amount"]) == 570.0

    # La demande concurrente est rejetée automatiquement
    assert client.get(f"{API}/rental-requests/{rid2}", headers=seeker2).json()["status"] == "REJECTED"


def test_rental_list_resilient_when_group_member_or_payment_table_missing(client, city_id, category_id):
    from sqlalchemy import text
    from app.infrastructure.database.connection import engine

    _, owner, _, seeker, _, rid = _setup_accepted_rental(client, city_id, category_id)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS group_member"))
        conn.execute(text("DROP TABLE IF EXISTS payment"))

    sent = client.get(f"{API}/rental-requests", params={"box": "sent"}, headers=seeker)
    assert sent.status_code == 200, sent.text
    assert len(sent.json()) == 1 and sent.json()[0]["id"] == rid

    recv = client.get(f"{API}/rental-requests", params={"box": "received"}, headers=owner)
    assert recv.status_code == 200, recv.text
    assert len(recv.json()) == 1 and recv.json()[0]["id"] == rid


def test_payment_simulation_survives_multi_instance_memory_reset(client, city_id, category_id):
    from app.application.interfaces.services import PaymentGateway
    from app.infrastructure.container import _SINGLETONS

    _, owner, _, seeker, _, rid = _setup_accepted_rental(client, city_id, category_id, price="750.00")
    client.patch(f"{API}/rental-requests/{rid}/status", json={"status": "ACCEPTED"}, headers=owner)

    init_res = client.post(f"{API}/payments/init", json={"rental_request_id": rid}, headers=seeker).json()
    ref = init_res["payment_ref"]

    sim = client.post(
        f"{API}/payments/sandbox/simulate",
        json={"payment_ref": ref, "action": "complete", "payment_method": "bank_card"},
        headers=seeker,
    )
    assert sim.status_code == 204

    # L'historique ne doit pas exposer le marqueur interne tant que le paiement est PENDING
    pending = client.get(f"{API}/payments", headers=seeker).json()[0]
    assert pending["ticket_code"] is None

    # Simule une 2e instance EC2 derrière l'ALB dont le cache mémoire _mock_payments est vide
    _SINGLETONS[PaymentGateway]._mock_payments.clear()

    ver = client.post(f"{API}/payments/verify", json={"payment_ref": ref}, headers=seeker)
    assert ver.status_code == 200, ver.text
    paid = ver.json()
    assert paid["status"] == "PAID"
    assert paid["payment_method"] == "bank_card"
    assert paid["ticket_number"] and paid["ticket_code"]
