from rest_framework import viewsets, filters
from django_filters.rest_framework import DjangoFilterBackend
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from .models import News, NewsCategory
from .serializers import NewsListSerializer, NewsDetailSerializer, NewsCategorySerializer

class NewsCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API для просмотра списка категорий новостей.
    """
    queryset = NewsCategory.objects.all()
    serializer_class = NewsCategorySerializer
    # Пагинация для категорий не нужна, их не будет так много
    pagination_class = None


class NewsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API для просмотра новостей.
    Показывает только опубликованные новости.
    """
    queryset = News.objects.filter(
        status=News.StatusChoices.PUBLISHED
        ).select_related('author', 'category').order_by('-is_featured', '-published_at')
    lookup_field = 'slug'

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['category__slug']
    search_fields = ['title', 'content']

    def get_serializer_class(self):
        if self.action == 'list':
            return NewsListSerializer
        return NewsDetailSerializer
    
    @method_decorator(cache_page(60 * 5))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)