from app.tests.integration.test_properties import prop_body, make_property
from app.tests.integration.test_workflows import future

API = "/api/v1"


def owner_user(client, email, first="Test", last="Owner"):
    r = client.post(
        f"{API}/auth/register",
        json={"email": email, "password": "Passw0rdOK", "first_name": first, "last_name": last, "roles": ["OWNER"]},
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    tok = client.post(f"{API}/auth/login", json={"email": email, "password": "Passw0rdOK"}).json()["access_token"]
    return uid, {"Authorization": f"Bearer {tok}"}


def test_owner_stats_summary_and_per_property(api, client, city_id, category_id):
    _, owner = owner_user(client, "owner@test.tn", first="Amira", last="Trabelsi")
    _, seeker = api.user("seeker@test.tn", ["SEEKER"])

    # Un chercheur ne peut pas consulter les statistiques propriétaire
    assert client.get(f"{API}/properties/mine/stats", headers=seeker).status_code == 403

    p1 = make_property(client, owner, city_id, category_id, title="Studio Lac 1", price="550")
    p2 = make_property(client, owner, city_id, category_id, publish=False, title="Appartement Marsa", price="800")

    # Simule vues, favoris, demande de location et visite sur p1
    assert client.get(f"{API}/properties/{p1['id']}", headers=seeker).status_code == 200
    assert client.put(f"{API}/favorites/{p1['id']}", headers=seeker).status_code == 200
    assert client.post(f"{API}/rental-requests", json={"property_id": p1["id"], "message": "Intéressé"}, headers=seeker).status_code == 201
    s, e = future()
    assert client.post(f"{API}/visits", json={"property_id": p1["id"], "slots": [{"starts_at": s, "ends_at": e}]}, headers=seeker).status_code == 201

    res = client.get(f"{API}/properties/mine/stats", headers=owner)
    assert res.status_code == 200, res.text
    data = res.json()
    summary = data["summary"]
    assert summary["total_properties"] == 2
    assert summary["total_views"] == 1
    assert summary["total_favorites"] == 1
    assert summary["total_rental_requests"] == 1
    assert summary["pending_rental_requests"] == 1
    assert summary["total_visits"] == 1
    assert summary["by_status"]["AVAILABLE"] == 1
    assert summary["by_status"]["DRAFT"] == 1

    by_id = {item["id"]: item for item in data["items"]}
    assert by_id[p1["id"]]["views"] == 1
    assert by_id[p1["id"]]["favorites"] == 1
    assert by_id[p1["id"]]["rental_requests"] == 1
    assert by_id[p1["id"]]["visits"] == 1
    assert by_id[p2["id"]]["views"] == 0


def test_admin_users_supervision_and_status_toggle(api, client):
    uid1, _ = api.user("salma@test.tn", ["SEEKER"], first="Salma", last="Mansour")
    uid2, _ = owner_user(client, "karim@test.tn", first="Karim", last="Zayani")
    admin = api.login("admin@test.tn", "AdminPass123")

    # US-56: recherche par nom et filtre par rôle
    r = client.get(f"{API}/admin/users", params={"q": "salma", "role": "SEEKER"}, headers=admin)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["first_name"] == "Salma"
    assert body["items"][0]["roles"] == ["SEEKER"]

    # US-57: suspendre puis réactiver un compte
    susp = client.patch(f"{API}/admin/users/{uid2}/status", json={"status": "SUSPENDED"}, headers=admin)
    assert susp.status_code == 200 and susp.json()["status"] == "SUSPENDED"
    assert client.post(f"{API}/auth/login", json={"email": "karim@test.tn", "password": "Passw0rdOK"}).status_code == 403

    react = client.patch(f"{API}/admin/users/{uid2}/status", json={"status": "ACTIVE"}, headers=admin)
    assert react.status_code == 200 and react.json()["status"] == "ACTIVE"
    assert client.post(f"{API}/auth/login", json={"email": "karim@test.tn", "password": "Passw0rdOK"}).status_code == 200


def test_admin_property_moderation_validate_and_reject(api, client, city_id, category_id):
    oid, owner = owner_user(client, "prop@test.tn", first="Youssef", last="Ben Ali")
    _, seeker = api.user("seek@test.tn", ["SEEKER"])
    admin = api.login("admin@test.tn", "AdminPass123")

    # Recherche enregistrée avec alerte
    client.post(f"{API}/saved-searches", json={"name": "Alerte", "filters": {"city_id": city_id}, "alert": True}, headers=seeker)

    # Propriétaire soumet une annonce pour validation (PENDING)
    created = client.post(
        f"{API}/properties",
        json=prop_body(city_id, category_id, submit_for_review=True, title="Villa Ennasr"),
        headers=owner,
    )
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    assert created.json()["status"] == "PENDING"

    # Non visible publiquement tant qu'elle est PENDING, mais visible par l'admin sans incrémenter les vues
    assert client.get(f"{API}/properties/{pid}").status_code == 404
    assert client.get(f"{API}/properties/{pid}", headers=admin).status_code == 200
    assert client.get(f"{API}/properties/{pid}", headers=admin).json()["view_count"] == 0

    # Le propriétaire ne peut pas s'auto-valider
    assert client.patch(f"{API}/properties/{pid}/status", json={"status": "AVAILABLE"}, headers=owner).status_code == 403

    # Non-admin ne peut pas modérer
    assert client.patch(f"{API}/admin/properties/{pid}/moderation", json={"status": "AVAILABLE"}, headers=owner).status_code == 403

    # US-58: stats globales reflètent l'annonce en attente
    st = client.get(f"{API}/admin/stats", headers=admin).json()
    assert st["pending_properties"] == 1 and st["available_properties"] == 0

    # US-59: rejet sans motif -> 422
    assert client.patch(
        f"{API}/admin/properties/{pid}/moderation",
        json={"status": "REJECTED", "reason": "   "},
        headers=admin,
    ).status_code == 422

    # US-59: rejet avec motif -> REJECTED + notification au propriétaire + motif visible
    rej = client.patch(
        f"{API}/admin/properties/{pid}/moderation",
        json={"status": "REJECTED", "reason": "Photos floues ou manquantes"},
        headers=admin,
    )
    assert rej.status_code == 200, rej.text
    assert rej.json()["status"] == "REJECTED"
    assert rej.json()["rejection_reason"] == "Photos floues ou manquantes"

    # Le propriétaire ne peut pas passer directement de REJECTED à AVAILABLE
    assert client.patch(f"{API}/properties/{pid}/status", json={"status": "AVAILABLE"}, headers=owner).status_code == 409

    # Le propriétaire resoumet (PENDING) puis l'admin valide (AVAILABLE)
    assert client.patch(f"{API}/properties/{pid}/status", json={"status": "PENDING"}, headers=owner).json()["status"] == "PENDING"
    val = client.patch(
        f"{API}/admin/properties/{pid}/moderation",
        json={"status": "AVAILABLE"},
        headers=admin,
    )
    assert val.status_code == 200 and val.json()["status"] == "AVAILABLE"
    assert client.get(f"{API}/properties").json()["total"] == 1

    # Notifications : le propriétaire a reçu 2 notifications (rejet + validation), le chercheur a reçu NEW_PROPERTY
    owner_notifs = client.get(f"{API}/notifications", headers=owner).json()["items"]
    assert len(owner_notifs) == 2
    assert any("validée" in n["title"].lower() for n in owner_notifs)
    assert any("rejetée" in n["title"].lower() for n in owner_notifs)
    seeker_notifs = client.get(f"{API}/notifications", headers=seeker).json()["items"]
    assert any(n["type"] == "NEW_PROPERTY" for n in seeker_notifs)
