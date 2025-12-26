from rest_framework import serializers
from .models import News, NewsCategory
from users.serializers import PublicUserProfileSerializer


class NewsCategorySerializer(serializers.ModelSerializer):
    """
    Сериализатор для категорий новостей
    """
    class Meta:
        model = NewsCategory
        fields = ['id', 'name', 'slug']


class NewsListSerializer(serializers.ModelSerializer):
    """
    Сериализатор для списка новостей.
    """
    author = PublicUserProfileSerializer(read_only=True)
    category = NewsCategorySerializer(read_only=True)

    class Meta:
        model = News
        fields = ['id', 'title', 'slug', 'author', 'category', 'published_at', 'preview_image']


class NewsDetailSerializer(serializers.ModelSerializer):
    """
    Сериализатор для детального просмотра новости.
    """
    author = PublicUserProfileSerializer(read_only=True)
    category = NewsCategorySerializer(read_only=True)

    related_news = serializers.SerializerMethodField()

    class Meta:
        model = News
        fields = ['id', 'title', 'slug', 'content', 'author', 'category', 'created_at', 'published_at', 'preview_image', 'related_news']

    def get_related_news(self, obj):
        """
        Возвращает список из 3-х похожих новостей.
        `obj` - это текущий экземпляр модели News.
        """
        # Если у новости нет категории, мы не можем найти похожие
        if not obj.category:
            return []
        
        # Находим похожие новости:
        # 1. Из той же категории, что и текущая новость (`obj`).
        # 2. Со статусом "Опубликовано".
        # 3. Исключаем саму текущую новость из списка.
        # 4. Сортируем по дате публикации (самые свежие первыми).
        # 5. Ограничиваем выборку первыми тремя.
        related_news_queryset = News.objects.filter(
            status=News.StatusChoices.PUBLISHED,
            category=obj.category
        ).exclude(pk=obj.pk).order_by('-published_at')[:3]

        # Сериализуем найденные новости, используя NewsListSerializer,
        # чтобы избежать отправки полного текста и других ненужных полей.
        # Передаем `context`, чтобы вложенные сериализаторы работали корректно.
        return NewsListSerializer(related_news_queryset, many=True, context=self.context).data