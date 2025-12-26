from rest_framework import serializers
from .models import Game, LegalDocument

# 
class GameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Game
        fields = ['id', 'name', 'slug', 'icon', 'skill_type', 'skill_label']

class LegalDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LegalDocument
        fields = ['slug', 'title', 'content', 'last_updated']