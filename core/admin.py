from django.contrib import admin
from .models import Workout


@admin.register(Workout)
class WorkoutAdmin(admin.ModelAdmin):
    list_display = ('id', 'owner', 'type', 'duration_min', 'calories', 'date', 'is_completed')
    list_filter = ('type', 'is_completed', 'date')
    search_fields = ('owner__username', 'notes')
    ordering = ('-date',)
