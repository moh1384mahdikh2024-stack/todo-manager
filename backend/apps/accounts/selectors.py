from .models import Profile, User
from django.core.cache import cache


class ProfileSelector:
    PROFILE_CACHE_TIMEOUT = 300

    @staticmethod
    def get_profile_cache_key(*, user_id):
        return f"profile:detail:{user_id}"

    @classmethod
    def get_user_profile(cls, *, user_id):
        cache_key = cls.get_profile_cache_key(user_id=user_id)
        profile = cache.get(cache_key)
        if profile is not None:
            return profile

        profile = Profile.objects.select_related("user").filter(user_id=user_id).first()

        if profile is not None:
            cache.set(cache_key, profile, cls.PROFILE_CACHE_TIMEOUT)

        return profile
