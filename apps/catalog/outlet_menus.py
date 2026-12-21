"""Independent outlet catalogs; null category.branch is the shared website catalog."""
from copy import deepcopy
from django.db import transaction
from apps.restaurants.models import Branch, Restaurant
from .models import Category, Product, OutletProductOverride, OutletMenuState, OutletTimePricingSchedule


def _copy(obj, **changes):
    values = {f.attname: deepcopy(getattr(obj, f.attname)) for f in obj._meta.concrete_fields
              if not f.primary_key and f.name not in ('created_at', 'updated_at')}
    values.update(changes)
    return type(obj).objects.create(**values)


@transaction.atomic
def ensure_outlet_menu(branch):
    # Serialize initialization and source edits using the same restaurant lock.
    Restaurant.objects.select_for_update().get(pk=branch.restaurant_id)
    if OutletMenuState.objects.filter(branch=branch).exists():
        return
    source = Branch.objects.filter(restaurant_id=branch.restaurant_id,
        outletmenustate__isnull=False).exclude(pk=branch.pk).order_by('-is_main_branch', '-pk').first()
    categories = Category.objects.filter(restaurant_id=branch.restaurant_id,
                                        branch=source)
    category_map = {c.pk: _copy(c, branch_id=branch.pk) for c in categories}
    products = list(Product.objects.filter(category_id__in=category_map))
    product_map = {p.pk: _copy(p, category_id=category_map[p.category_id].pk) for p in products}
    for old in products:
        new = product_map[old.pk]
        new.combo_items = [{**row, 'product_id': product_map[row['product_id']].pk}
                          for row in old.combo_items if row['product_id'] in product_map]
        new.save(update_fields=['combo_items'])
        for variant in old.variants.all():
            _copy(variant, product_id=new.pk)
        for group in old.modifier_groups.all():
            copied = _copy(group, product_id=new.pk)
            for option in group.options.all():
                _copy(option, group_id=copied.pk)
        for price in old.time_pricings.all():
            _copy(price, product_id=new.pk)
        # Preserve this existing outlet's price and visibility settings on upgrade.
        override = OutletProductOverride.objects.filter(branch=source or branch, product=old).first()
        if override:
            _copy(override, branch_id=branch.pk, product_id=new.pk)
        # Inventory belongs to an outlet, so only retain recipes already owned by it.
        for recipe in old.recipe_items.filter(inventory_item__branch=branch, variant__isnull=True):
            _copy(recipe, product_id=new.pk)
    if source:
        for schedule in OutletTimePricingSchedule.objects.filter(branch=source):
            _copy(schedule, branch_id=branch.pk,
                  product_ids=[product_map[pid].pk for pid in schedule.product_ids if pid in product_map])
    OutletMenuState.objects.create(branch=branch)
    from .services import menu_changed
    menu_changed(branch_id=branch.pk)
