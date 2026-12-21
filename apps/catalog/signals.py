from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.restaurants.models import Branch
from .outlet_menus import ensure_outlet_menu


@receiver(post_save, sender=Branch, dispatch_uid='catalog.initialize_outlet_menu')
def initialize_outlet_menu(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        ensure_outlet_menu(instance)
