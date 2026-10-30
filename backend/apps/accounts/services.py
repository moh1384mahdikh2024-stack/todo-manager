import logging

from django.contrib.auth.models import AbstractUser
from django.db import transaction
from .models import User, Profile

logger = logging.getLogger(__name__)


class RegisterUser:

    @staticmethod
    @transaction.atomic
    def register(*, validated_data):
        user = User.objects.create_user(
            email=validated_data.pop('email'),
            password=validated_data.pop('password'),
            **validated_data
        )
        logger.info('User registered successfully | user_id = %s', user.id)
        return user


class UserService:

    @staticmethod
    @transaction.atomic
    def update(*, first_name=None, last_name=None, user_id):
        user = User.objects.get(id=user_id)
        if first_name:
            user.first_name = first_name
        if last_name:
            user.last_name = last_name
        user.save()
        logger.info('User updated successfully | user_id = %s', user.id)
        return user

# class ProfileService:
#
#     @staticmethod
#     @transaction.atomic
#     def update(*, validated_data,user_id):
#         profile = User.objects.get(id=user_id).profile
#
