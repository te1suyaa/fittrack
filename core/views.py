from datetime import timedelta

from django.contrib.auth.models import User
from django.db.models import Sum, Count, Avg
from django.utils import timezone

from rest_framework import viewsets, status, generics
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from drf_spectacular.utils import (
    extend_schema, extend_schema_view, OpenApiParameter, OpenApiExample
)
from drf_spectacular.types import OpenApiTypes

from .models import Workout
from .serializers import (
    WorkoutListSerializer, WorkoutDetailSerializer, RegisterSerializer
)
from .permissions import IsOwner


@extend_schema(
    summary='Регистрация пользователя',
    description='Создаёт нового пользователя и возвращает токен авторизации. '
                 'Не требует аутентификации.',
)
class RegisterView(generics.CreateAPIView):
    """
    POST /api/auth/register/

    Регистрация нового пользователя. Не требует авторизации (AllowAny).
    Возвращает токен для немедленного использования в последующих запросах.
    """

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            'message': f'Пользователь {user.username} успешно создан',
            'token': token.key,
            'user_id': user.id,
            'username': user.username,
        }, status=status.HTTP_201_CREATED)


@extend_schema_view(
    list=extend_schema(
        summary='Список тренировок',
        description='Возвращает все тренировки текущего пользователя. '
                     'Поддерживает фильтрацию по типу тренировки (?type=cardio).',
        parameters=[
            OpenApiParameter(
                name='type',
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                description='Фильтр по типу тренировки: '
                             'cardio/strength/yoga/swimming/cycling/walking/other',
                required=False,
                enum=['cardio', 'strength', 'yoga', 'swimming', 'cycling', 'walking', 'other'],
            )
        ],
        responses={200: WorkoutListSerializer(many=True)},
    ),
    create=extend_schema(
        summary='Создать тренировку',
        description='Создаёт новую запись о тренировке. Владелец устанавливается автоматически.',
        examples=[
            OpenApiExample(
                name='Пример создания',
                value={
                    'type': 'cardio',
                    'duration_min': 30,
                    'calories': 250,
                    'date': '2026-06-14',
                    'notes': 'Утренняя пробежка в парке',
                    'is_completed': True,
                },
                request_only=True,
            )
        ],
    ),
    retrieve=extend_schema(summary='Получить тренировку по ID'),
    update=extend_schema(summary='Полное обновление тренировки'),
    partial_update=extend_schema(summary='Частичное обновление тренировки'),
    destroy=extend_schema(summary='Удалить тренировку'),
)
class WorkoutViewSet(viewsets.ModelViewSet):
    """
    CRUD для тренировок пользователя.

    Каждый пользователь видит и может изменять только свои объекты —
    изоляция реализована через get_queryset() (filter по owner) и
    permission IsOwner (для доступа к конкретному объекту).
    """

    permission_classes = [IsAuthenticated, IsOwner]

    def get_queryset(self):
        """Возвращать только объекты текущего пользователя."""
        qs = Workout.objects.filter(owner=self.request.user)

        # Фильтрация через query-параметры (?type=cardio)
        workout_type = self.request.query_params.get('type')
        if workout_type:
            qs = qs.filter(type=workout_type)

        return qs

    def get_serializer_class(self):
        """Использовать разные сериализаторы для списка и деталей."""
        if self.action == 'list':
            return WorkoutListSerializer
        return WorkoutDetailSerializer

    def perform_create(self, serializer):
        """Автоматически назначить владельца при создании."""
        serializer.save(owner=self.request.user)

    @extend_schema(
        summary='Сводка за неделю',
        description='Возвращает суммарные калории и время тренировок текущего '
                     'пользователя за последние 7 дней, а также разбивку по типам тренировок.',
        responses={200: OpenApiTypes.OBJECT},
    )
    @action(detail=False, methods=['get'], url_path='weekly_summary')
    def weekly_summary(self, request):
        """
        GET /api/workouts/weekly_summary/

        Особая бизнес-логика: суммарные калории и время за последние 7 дней,
        а также распределение тренировок по типам (количество и суммарное
        время каждого типа).
        """
        week_ago = timezone.now().date() - timedelta(days=7)
        qs = self.get_queryset().filter(date__gte=week_ago)

        totals = qs.aggregate(
            total_min=Sum('duration_min'),
            total_cal=Sum('calories'),
        )

        by_type = qs.values('type').annotate(
            count=Count('id'),
            total_duration_min=Sum('duration_min'),
            total_calories=Sum('calories'),
        ).order_by('-total_calories')

        return Response({
            'period': f'{week_ago.isoformat()} — {timezone.now().date().isoformat()}',
            'total_min': totals['total_min'] or 0,
            'total_cal': totals['total_cal'] or 0,
            'workouts_count': qs.count(),
            'by_type': list(by_type),
        })

    @extend_schema(
        summary='Общая статистика',
        description='Возвращает общую статистику по всем тренировкам пользователя: '
                     'количество, среднюю длительность, распределение по типам.',
        responses={200: OpenApiTypes.OBJECT},
    )
    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request):
        """
        GET /api/workouts/stats/

        Дополнительная статистика: общее количество тренировок,
        среднее время и калории, количество завершённых/незавершённых.
        """
        qs = self.get_queryset()

        type_dist = qs.values('type').annotate(count=Count('id'))
        averages = qs.aggregate(
            avg_duration=Avg('duration_min'),
            avg_calories=Avg('calories'),
        )

        return Response({
            'total_workouts': qs.count(),
            'type_distribution': list(type_dist),
            'avg_duration_min': round(averages['avg_duration'] or 0, 1),
            'avg_calories': round(averages['avg_calories'] or 0, 1),
            'completed_count': qs.filter(is_completed=True).count(),
            'not_completed_count': qs.filter(is_completed=False).count(),
        })
