from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Workout


# ── Сериализатор для списка (облегчённый) ─────────────────
class WorkoutListSerializer(serializers.ModelSerializer):
    """Краткое представление для GET /workouts/ — только ключевые поля."""

    owner_username = serializers.CharField(source='owner.username', read_only=True)
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Workout
        fields = [
            'id', 'type', 'type_display', 'duration_min', 'calories',
            'date', 'is_completed', 'owner_username',
        ]
        read_only_fields = ['id', 'owner_username', 'type_display']


# ── Сериализатор для деталей (полный) ─────────────────────
class WorkoutDetailSerializer(serializers.ModelSerializer):
    """Полное представление для GET /workouts/<id>/, POST, PUT, PATCH."""

    owner_username = serializers.CharField(source='owner.username', read_only=True)
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Workout
        fields = '__all__'
        read_only_fields = ['id', 'owner', 'created_at', 'updated_at', 'owner_username', 'type_display']

    def validate_duration_min(self, value):
        """Длительность тренировки должна быть положительной и реалистичной."""
        if value <= 0:
            raise serializers.ValidationError('Длительность должна быть больше 0 минут.')
        if value > 600:
            raise serializers.ValidationError('Длительность не может превышать 600 минут.')
        return value

    def validate_calories(self, value):
        """Калории не могут быть отрицательными и должны быть в разумных пределах."""
        if value < 0:
            raise serializers.ValidationError('Калории не могут быть отрицательными.')
        if value > 5000:
            raise serializers.ValidationError('Значение калорий выглядит некорректным (> 5000).')
        return value


# ── Сериализатор для регистрации ─────────────────────────
class RegisterSerializer(serializers.ModelSerializer):
    """Регистрация нового пользователя. Возвращает токен."""

    password = serializers.CharField(
        write_only=True, min_length=8, style={'input_type': 'password'}
    )
    password2 = serializers.CharField(
        write_only=True, style={'input_type': 'password'}, label='Подтверждение пароля'
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password2']

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({'password': 'Пароли не совпадают.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user
