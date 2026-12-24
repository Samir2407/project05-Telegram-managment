import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_price_price_date"),
    ]

    operations = [
        migrations.RenameField(
            model_name="price",
            old_name="price_date",
            new_name="starts_at",
        ),
        migrations.AlterField(
            model_name="price",
            name="starts_at",
            field=models.DateField(
                db_index=True, default=django.utils.timezone.localdate, verbose_name="starts at"
            ),
        ),
    ]
