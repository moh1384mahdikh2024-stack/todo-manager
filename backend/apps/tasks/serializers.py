from django.utils import timezone
from rest_framework import serializers

from apps.categories.serializers import CategoryBriefSerializer
from apps.accounts.serializers import UserBriefSerializer
from apps.common.serializers.fields import UserDatetimeField

from .models import Task, SubTask


class TaskSerializer(serializers.ModelSerializer):
    category = CategoryBriefSerializer()
    owner = UserBriefSerializer(read_only=True)

    start_date = UserDatetimeField(required=False, allow_null=True)
    due_date = UserDatetimeField(required=False, allow_null=True)

    started_at = UserDatetimeField(read_only=True)
    completed_at = UserDatetimeField(read_only=True)
    canceled_at = UserDatetimeField(read_only=True)

    class Meta:
        model = Task
        fields = ['id', 'name', 'owner', 'category', 'description', 'status', 'priority', 'start_date', 'due_date',
                  'started_at', 'completed_at', 'canceled_at']
        read_only_fields = ['id', 'status']

    def validate(self, attrs) :
        start_date = attrs.get('start_date', None)
        due_date = attrs.get('due_date', None)
        if start_date is not None and due_date is not None:
            if start_date > due_date:
                raise serializers.ValidationError('Start date cannot be greater than due date')
        return attrs


    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)


class TaskStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ['status']
        extra_kwargs = {
            'status': {
                'write_only': True
            }}

    def validate(self, attrs):
        status = attrs.get('status', None)
        old_status = self.instance.status
        if not status == old_status + 1 or not status == old_status - 1:
            raise serializers.ValidationError('Task status is invalid')
        return attrs


    def update(self, instance, validated_data):
        status=  validated_data.get('status', None)
        if status is not None:
            if status == 3:
                validated_data['completed_at'] = timezone.now()
            elif status == 4:
                validated_data['canceled_at'] = timezone.now()
            if status == 2:
                validated_data['started_at'] = timezone.now()


        super().update(instance, validated_data)



