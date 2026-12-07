from io import BytesIO

import pytest

from app.application.interfaces.services import UploadedFile
from app.core.exceptions import NotFoundError, ValidationFailedError
from app.infrastructure.external_services.services import LocalFileStorage, S3FileStorage, SesEmailSender

MIMES = {"image/png": ".png", "image/jpeg": ".jpg"}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


def test_valid_png_saved_privately(tmp_path):
    st = LocalFileStorage(str(tmp_path))
    path = st.save("x", UploadedFile("a.png", "image/png", PNG), MIMES, 1000, private=True)
    assert path.startswith("private/x/") and path.endswith(".png")
    assert st.read(path) == PNG


@pytest.mark.parametrize("file", [
    UploadedFile("a.exe", "application/x-msdownload", b"MZ"),
    UploadedFile("a.png", "image/png", b"not really a png"),          # mauvaise signature
    UploadedFile("a.jpg", "image/png", PNG),                          # extension != type
    UploadedFile("a.png", "image/png", b""),                          # vide
    UploadedFile("a.png", "image/png", PNG + b"0" * 2000),            # trop gros
])
def test_rejected_files(tmp_path, file):
    with pytest.raises(ValidationFailedError):
        LocalFileStorage(str(tmp_path)).save("x", file, MIMES, 1000, private=False)


def test_path_traversal_blocked(tmp_path):
    (tmp_path.parent / "secret.txt").write_text("s")
    with pytest.raises(NotFoundError):
        LocalFileStorage(str(tmp_path)).read("../secret.txt")


class _FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType, ServerSideEncryption):
        self.objects[(Bucket, Key)] = (Body, ContentType, ServerSideEncryption)

    def get_object(self, Bucket, Key):
        if (Bucket, Key) not in self.objects:
            raise FileNotFoundError(Key)
        return {"Body": BytesIO(self.objects[(Bucket, Key)][0])}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key), None)


class _FakeSES:
    def __init__(self):
        self.sent = []

    def send_email(self, Source, Destination, Message):
        self.sent.append((Source, Destination["ToAddresses"], Message["Subject"]["Data"], Message["Body"]["Text"]["Data"]))


def test_s3_storage_save_read_delete_and_traversal():
    fake = _FakeS3()
    st = S3FileStorage(bucket="darmate-test", client=fake)
    key = st.save("properties", UploadedFile("photo.png", "image/png", PNG), MIMES, 1000, private=False)
    assert key.startswith("public/properties/") and key.endswith(".png")
    assert fake.objects[("darmate-test", key)][2] == "AES256"
    assert st.read(key) == PNG
    with pytest.raises(NotFoundError):
        st.read("../secret.txt")
    st.delete(key)
    with pytest.raises(NotFoundError):
        st.read(key)


def test_ses_email_sender_sends_message():
    fake = _FakeSES()
    mailer = SesEmailSender(sender="noreply@darmate.tn", client=fake)
    mailer.send("user@test.tn", "Sujet", "Corps")
    assert fake.sent == [("noreply@darmate.tn", ["user@test.tn"], "Sujet", "Corps")]
