from rest_framework.permissions import BasePermission


class IsOwner(BasePermission):
    """
    Разрешить доступ к объекту только его владельцу.

    Используется совместно с IsAuthenticated. Применяется на уровне
    объекта (has_object_permission): для запросов на чтение/изменение/
    удаление конкретной тренировки проверяется, что текущий пользователь
    является её владельцем. Если нет — DRF вернёт 404 Not Found
    (объект "не существует" для чужого пользователя).
    """

    message = 'У вас нет прав для доступа к этому объекту.'

    def has_object_permission(self, request, view, obj):
        # obj.owner — поле ForeignKey(User) в модели Workout
        return obj.owner == request.user
