from django.core.management.base import BaseCommand, CommandError
from apps.restaurants.models import Branch
from apps.catalog.models import Product
from apps.catalog.outlet_menus import ensure_outlet_menu


class Command(BaseCommand):
    help = 'Copy existing menu items into outlets that have no products; keep existing outlet menus intact.'

    def add_arguments(self, parser):
        parser.add_argument('--outlet', type=int, help='Initialize only this outlet ID.')

    def handle(self, *args, **options):
        branches = Branch.objects.all().order_by('restaurant_id', '-is_main_branch', 'pk')
        if options['outlet'] is not None:
            branches = branches.filter(pk=options['outlet'])
            if not branches.exists():
                raise CommandError('Outlet not found.')
        for branch in branches:
            before = Product.objects.filter(category__branch=branch).count()
            ensure_outlet_menu(branch)
            after = Product.objects.filter(category__branch=branch).count()
            self.stdout.write(f'Outlet {branch.pk}: {before} -> {after} menu products')
            if not after:
                self.stderr.write(f'Outlet {branch.pk}: no source menu products exist in this database.')
