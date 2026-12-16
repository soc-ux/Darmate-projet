API = "/api/v1"


def _user(client, email, role="SEEKER"):
    r = client.post(
        f"{API}/auth/register",
        json={
            "email": email,
            "password": "Passw0rdOK",
            "first_name": "Test",
            "last_name": "User",
            "roles": [role],
        },
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    login = client.post(f"{API}/auth/login", json={"email": email, "password": "Passw0rdOK"})
    assert login.status_code == 200, login.text
    return uid, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_reading_conversation_marks_its_message_notifications_read(client):
    _, a = _user(client, "sender@test.tn")
    bid, b = _user(client, "receiver@test.tn")
    cid_other, c = _user(client, "other_sender@test.tn")

    conv1 = client.post(f"{API}/conversations", json={"user_id": bid}, headers=a).json()["id"]
    conv2 = client.post(f"{API}/conversations", json={"user_id": bid}, headers=c).json()["id"]

    # Send two messages in conv1 and one in conv2
    assert client.post(f"{API}/conversations/{conv1}/messages", json={"body": "Salut 1"}, headers=a).status_code == 201
    assert client.post(f"{API}/conversations/{conv1}/messages", json={"body": "Salut 2"}, headers=a).status_code == 201
    assert client.post(f"{API}/conversations/{conv2}/messages", json={"body": "Autre conv"}, headers=c).status_code == 201

    notifs_before = client.get(f"{API}/notifications", headers=b).json()
    assert notifs_before["unread_count"] == 3

    # Opening/reading conv1 marks only conv1 message notifications as read
    assert client.patch(f"{API}/conversations/{conv1}/read", headers=b).status_code == 204

    notifs_after = client.get(f"{API}/notifications", headers=b).json()
    assert notifs_after["unread_count"] == 1
    unread_links = [n["link"] for n in notifs_after["items"] if not n["is_read"]]
    assert unread_links == [f"/messages/{conv2}"]

    # Reading conv2 clears remaining unread count
    assert client.patch(f"{API}/conversations/{conv2}/read", headers=b).status_code == 204
    assert client.get(f"{API}/notifications", headers=b).json()["unread_count"] == 0


def test_conversation_unread_count_and_attachment_security(client):
    import io
    from datetime import timedelta
    from sqlalchemy import text
    from app.infrastructure.database.connection import engine

    _, a = _user(client, "alice@test.tn")
    bid, b = _user(client, "bob@test.tn")
    _, stranger = _user(client, "stranger@test.tn")

    conv = client.post(f"{API}/conversations", json={"user_id": bid}, headers=a).json()["id"]
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    att_res = client.post(
        f"{API}/conversations/{conv}/attachments",
        files={"file": ("photo.png", io.BytesIO(png), "image/png")},
        headers=a,
    )
    assert att_res.status_code == 201, att_res.text
    msg = att_res.json()
    assert len(msg["attachments"]) == 1
    att_id = msg["attachments"][0]["id"]

    # Simule un décalage horaire serveur (ex. MySQL NOW() en UTC+1) sur created_at
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE message SET created_at = :future WHERE id = :id"),
            {"future": "2099-01-01 00:00:00", "id": msg["id"]},
        )

    assert client.get(f"{API}/conversations", headers=b).json()[0]["unread_count"] == 1
    assert client.patch(f"{API}/conversations/{conv}/read", headers=b).status_code == 204
    assert client.get(f"{API}/conversations", headers=b).json()[0]["unread_count"] == 0

    # Sécurité : membres autorisés, tiers refusé (404), non authentifié refusé (401)
    dl = client.get(f"{API}/attachments/{att_id}", headers=b)
    assert dl.status_code == 200 and dl.content == png
    assert dl.headers.get("x-content-type-options") == "nosniff"
    assert client.get(f"{API}/attachments/{att_id}", headers=stranger).status_code == 404
    assert client.get(f"{API}/attachments/{att_id}").status_code == 401
    # Fichier avec caractères Unicode (ex. Capture d’écran Windows en français)
    uni_res = client.post(
        f"{API}/conversations/{conv}/attachments",
        files={"file": ("Capture d’écran 2026-12-16.png", io.BytesIO(png), "image/png")},
        headers=a,
    )
    assert uni_res.status_code == 201, uni_res.text
    uni_id = uni_res.json()["attachments"][0]["id"]
    uni_dl = client.get(f"{API}/attachments/{uni_id}", headers=b)
    assert uni_dl.status_code == 200 and uni_dl.content == png
    assert "filename*=UTF-8''" in uni_dl.headers.get("content-disposition", "")
    # Fichier non autorisé refusé
    bad = client.post(
        f"{API}/conversations/{conv}/attachments",
        files={"file": ("evil.html", io.BytesIO(b"<script>alert(1)</script>"), "text/html")},
        headers=a,
    )
    assert bad.status_code == 422
