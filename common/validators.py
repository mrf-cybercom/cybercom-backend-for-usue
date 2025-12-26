from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
import os

@deconstructible
class FileValidator(object):
    """
    Кастомный валидатор для файлов. Проверяет расширение и размер.
    """
    def __init__(self, allowed_extensions=None, max_size=None):
        self.allowed_extensions = allowed_extensions
        self.max_size = max_size

    def __call__(self, value):
        # Получаем имя и расширение файла
        filename = value.name
        ext = os.path.splitext(filename)[1].lower()

        # 1. Проверка расширения
        if self.allowed_extensions and ext not in self.allowed_extensions:
            raise ValidationError(
                f"Неподдерживаемый тип файла. Разрешены только: {', '.join(self.allowed_extensions)}"
            )
        
        # 2. Проверка размера файла
        if self.max_size and value.size > self.max_size:
            # Преобразуем байты в мегабайты для красивого вывода
            max_size_mb = self.max_size / (1024 * 1024)
            raise ValidationError(
                f"Размер файла не должен превышать {max_size_mb:.2f} МБ."
            )
        