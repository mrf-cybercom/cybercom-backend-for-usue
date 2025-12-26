from django.contrib.auth.models import BaseUserManager

class UserManager(BaseUserManager):
    """
    Кастомный менеджер для нашей модели User.
    """
    def create_user(self, nickname, email, password, fullName, studyGroup, **extra_fields):
        """
        Создает и сохраняет пользователя с никнеймом, email и паролем.
        """
        if not nickname:
            raise ValueError('The nickname must be set')
        if not email:
            raise ValueError('The Email must be set')
        if not fullName:
            raise ValueError('The full name must be set')
        if not studyGroup:
            raise ValueError('The study group must be set')
        
        email = self.normalize_email(email)
        user = self.model(nickname=nickname, email=email, password=password, fullName=fullName, studyGroup=studyGroup, **extra_fields)
        user.set_password(password)
        user.save(using=self.db)
        return user
    
    def create_superuser(self, nickname, email, password, fullName, studyGroup, **extra_fields):
        """
        Создает и сохраняет суперпользователя с email и паролем.
        """
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        # Мы используем наш же метод create_user, чтобы избежать дублирования кода
        return self.create_user(nickname, email, password, fullName, studyGroup, **extra_fields)