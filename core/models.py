from django.db import models
from django.contrib.auth.models import User


class Workout(models.Model):
    """
    Запись о тренировке в журнале FitTrack.

    Каждая тренировка принадлежит одному пользователю (владельцу).
    Хранит тип тренировки, длительность, потраченные калории, дату и заметки.
    """

    TYPE_CHOICES = [
        ('cardio', 'Кардио'),
        ('strength', 'Силовая'),
        ('yoga', 'Йога'),
        ('swimming', 'Плавание'),
        ('cycling', 'Велоспорт'),
        ('walking', 'Ходьба'),
        ('other', 'Другое'),
    ]

    # Связь с пользователем — обязательна для всех вариантов
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='workouts',
        verbose_name='Владелец',
    )

    # Основные поля
    type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES,
        default='other',
        verbose_name='Тип тренировки',
    )
    duration_min = models.PositiveIntegerField(
        verbose_name='Длительность (мин)',
    )
    calories = models.PositiveIntegerField(
        default=0,
        verbose_name='Калории',
    )
    date = models.DateField(
        verbose_name='Дата тренировки',
    )
    notes = models.TextField(
        blank=True,
        verbose_name='Заметки',
    )
    is_completed = models.BooleanField(
        default=True,
        verbose_name='Завершена',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создано')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлено')

    class Meta:
        ordering = ['-date', '-created_at']
        verbose_name = 'Тренировка'
        verbose_name_plural = 'Тренировки'

    def __str__(self):
        return f'{self.owner.username}: {self.get_type_display()} ({self.date})'
