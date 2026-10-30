import pytest
import uuid
from django.db import IntegrityError, transaction
from django.template.backends import django

from apps.accounts.models import Profile, User


@pytest.mark.django_db
def test_user_creation():
    email = 'test@test.com'
    password = 'StrongPass1234@'

    user = User.objects.create_user(
        email=email,
        password=password,
    )

    assert isinstance(user, User)
    assert user.email == email
    assert isinstance(user.id, uuid.UUID)
    assert str(user) == email


@pytest.mark.django_db
def test_user_password_is_hashed():
    email = 'test@test.com'
    raw_password = 'StrongPass1234@'

    user = User.objects.create_user(
        email=email,
        password=raw_password,
    )

    assert user.password != raw_password
    assert user.check_password(raw_password)
    assert not user.check_password('WrongPassword1234@')


@pytest.mark.django_db
def test_user_email_must_be_unique():
    email = 'test@test.com'
    password = 'StrongPass1234@'

    user = User.objects.create_user(
        email=email,
        password=password,
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=password,
            )


@pytest.mark.django_db
def test_user_profile_default_values():
    email = 'test@test.com'
    password = 'StrongPass1234@'

    user = User.objects.create_user(
        email=email,
        password=password,
    )
    profile = Profile.objects.get(user=user)
    assert profile.language == Profile.LanguagesOption.ENGLISH
    assert profile.theme == Profile.ThemeOption.SYSTEM
    assert profile.primary_color == Profile.PrimaryColorOption.PURPLE
    assert profile.timezone == "UTC"
    assert profile.avatar.name == ''


@pytest.mark.django_db
def test_profile_string_representation():
    user = User.objects.create_user(
        email="ali@example.com",
        password="StrongPassword123!",
        first_name="Ali",
        last_name="Ahmadi",
    )
    profile = user.profile

    assert str(profile) == "Ali Ahmadi"


@pytest.mark.django_db
def test_profile_display_name_takes_precedence():
    user = User.objects.create_user(
        email="ali@example.com",
        password="StrongPassword123!",
        first_name="Ali",
        last_name="Ahmadi",
    )
    profile = user.profile
    profile.display_name = "Decan"
    profile.save(update_fields=["display_name"])

    assert str(profile) == "Decan"
