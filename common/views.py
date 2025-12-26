from rest_framework import viewsets
from .models import LegalDocument
from .serializers import LegalDocumentSerializer

class LegalDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API для получения текстов юридических документов.
    """
    queryset = LegalDocument.objects.filter(is_active=True)
    serializer_class = LegalDocumentSerializer
    lookup_field = 'slug' # Позволяет делать запросы по слагу: /api/legal/TOS/
    pagination_class = None # Документов мало, пагинация не нужна