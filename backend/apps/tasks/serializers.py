from django.utils import timezone
from rest_framework import serializers

from apps.categories.serializers import CategoryBriefSerializer
from apps.categories.models import Category
from apps.accounts.serializers import UserBriefSerializer
from apps.common.serializers.fields import UserDatetimeField

from .models import Task, SubTask


class TaskSerializer(serializers.ModelSerializer):
    category = CategoryBriefSerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        source="category",
        queryset=Category.objects.none(),
        write_only=True
    )
    owner = UserBriefSerializer(read_only=True)

    start_date = UserDatetimeField(required=False, allow_null=True)
    due_date = UserDatetimeField(required=False, allow_null=True)

    started_at = UserDatetimeField(read_only=True)
    completed_at = UserDatetimeField(read_only=True)
    canceled_at = UserDatetimeField(read_only=True)

    def get_fields(self):
        fields = super().get_fields()

        request = self.context.get("request")

        if request and request.user.is_authenticated:
            fields["category_id"].queryset = Category.objects.filter(
                owner=request.user
            )

        return fields

    class Meta:
        model = Task
        fields = ['id', 'name', 'owner', 'category', 'category_id','description', 'status', 'priority', 'start_date', 'due_date',
                  'started_at', 'completed_at', 'canceled_at']
        read_only_fields = ['id', 'status']

    def validate(self, attrs) :
        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None)
        )

        due_date = attrs.get(
            "due_date",
            getattr(self.instance, "due_date", None)
        )

        if (
                start_date is not None
                and due_date is not None
                and start_date > due_date
        ):
            raise serializers.ValidationError({
                "due_date": "Due date must be greater than start date."
            })

        return attrs


    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)


class TaskStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ['status']
        # extra_kwargs = {
        #     'status': {
        #         'write_only': True
        #     }}

    def validate(self, attrs):
        new_status = attrs.get("status")
        old_status = self.instance.status

        allowed_transitions = {
            Task.Status.TODO: [
                Task.Status.IN_PROGRESS,
                Task.Status.CANCELED,
            ],
            Task.Status.IN_PROGRESS: [
                Task.Status.COMPLETED,
                Task.Status.CANCELED,
            ],
            Task.Status.COMPLETED: [],
            Task.Status.CANCELED: [],
            Task.Status.EXPIRED: [],
        }

        if new_status not in allowed_transitions[old_status]:
            raise serializers.ValidationError({
                "status": "Invalid status transition."
            })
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


        return super().update(instance, validated_data)



