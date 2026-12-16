import logging

from rest_framework import serializers

from apps.accounts.serializers import UserBriefSerializer
from apps.categories.models import Category

logger = logging.getLogger(__name__)


class CategorySerializer(serializers.ModelSerializer):
    owner = UserBriefSerializer(read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'owner', 'color', 'is_default']
        read_only_fields = ['id', 'is_default']

    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)

