import pytest

from apps.accounts.models import User


@pytest.mark.django_db
def test_create_user_success():
    user = User.objects.create_user(
        email="ali@example.com",
        password="StrongPassword123!",
    )

    assert user.pk is not None
    assert user.email == "ali@example.com"
    assert user.check_password("StrongPassword123!")
    assert user.is_staff is False
    assert user.is_superuser is False


@pytest.mark.django_db
def test_create_user_without_email():
    with pytest.raises(ValueError, match="Users must have an email address"):
        User.objects.create_user(
            email="",
            password="StrongPassword123!",
        )


@pytest.mark.django_db
def test_create_user_normalizes_email():
    user = User.objects.create_user(
        email="ali@EXAMPLE.COM",
        password="StrongPassword123!",
    )

    assert user.email == "ali@example.com"


@pytest.mark.django_db
def test_create_superuser_success():
    user = User.objects.create_superuser(
        email="admin@example.com",
        password="StrongPassword123!",
    )

    assert user.pk is not None
    assert user.is_staff is True
    assert user.is_superuser is True
    assert user.is_active is True
    assert user.check_password("StrongPassword123!")


def test_create_superuser_without_password():
    with pytest.raises(ValueError, match="Superuser must have a password"):
        User.objects.create_superuser(
            email="admin@example.com",
            password=None,
        )


@pytest.mark.django_db
def test_create_superuser_without_staff_status():
    with pytest.raises(ValueError, match="Superuser must have is_staff=True"):
        User.objects.create_superuser(
            email="admin@example.com",
            password="StrongPassword123!",
            is_staff=False,
        )


@pytest.mark.django_db
def test_create_superuser_without_superuser_status():
    with pytest.raises(ValueError, match="Superuser must have is_superuser=True"):
        User.objects.create_superuser(
            email="admin@example.com",
            password="StrongPassword123!",
            is_superuser=False,
        )
