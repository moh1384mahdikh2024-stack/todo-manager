import pytest

from apps.accounts.models import User, Profile


@pytest.mark.django_db
def test_profile_is_created_when_user_is_created():
    user = User.objects.create_user(
        email="signal-test@example.com",
        password="StrongPassword123!",
    )

    assert Profile.objects.filter(user=user).exists()
    assert Profile.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_profile_is_not_duplicated_when_user_is_updated():
    user = User.objects.create_user(
        email="signal-test@example.com",
        password="StrongPassword123!",
    )
    
    profile = Profile.objects.get(user=user)

    user.first_name = "Ali"
    user.save()

    assert Profile.objects.filter(user=user).count() == 1
    assert Profile.objects.get(user=user).pk == profile.pk
