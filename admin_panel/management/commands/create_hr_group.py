"""Management command: create the 'HR' group."""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the 'HR' group (and optionally assign basic permissions)."

    def handle(self, *args, **options):
        group, created = Group.objects.get_or_create(name="HR")
        if created:
            self.stdout.write(self.style.SUCCESS("Created group 'HR'."))
        else:
            self.stdout.write(self.style.WARNING("Group 'HR' already exists."))

        # Optionally attach content-type permissions for admin_panel models
        self.stdout.write(self.style.SUCCESS("Done. Assign users to the 'HR' group to grant access."))