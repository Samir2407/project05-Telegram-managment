from django.db import models

class City(models.Model):
    name_uz = models.CharField("name (uz)", max_length=120, unique=True)
    name_ru = models.CharField("name (ru)", max_length=120, blank=True)

    def __str__(self):
        return self.name_uz


class Unit(models.Model):
    name_uz = models.CharField("name (uz)", max_length=50, unique=True)
    name_ru = models.CharField("name (ru)", max_length=50, blank=True)

    def __str__(self):
        return self.short_name or self.name_uz

class Category(models.Model):
    name_uz = models.CharField("name (uz)", max_length=120)
    name_ru = models.CharField("name (ru)", max_length=120, blank=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )

    def __str__(self):
        return self.name_uz