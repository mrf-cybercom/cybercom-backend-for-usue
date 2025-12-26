from tournaments.models import Tournament

def new_tournaments_badge(request):
    """
    Возвращает количество турниров с открытой регистрацией.
    Функция должна принимать `request` в качестве аргумента.
    """
    # Выполняем запрос к базе данных
    count = Tournament.objects.filter(status=Tournament.StatusChoices.REGISTRATION).count()

    # Возвращаем количество. Если оно 0, вернется None и бейдж не будет показан.
    return count if count > 0 else ""