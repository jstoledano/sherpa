from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cartografia", "0014_comunidad"),
    ]

    operations = [
        migrations.AddField(
            model_name="manzana",
            name="id_comunidad",
            field=models.PositiveIntegerField(
                default=999,
                help_text="Identificador de comunidad (1-399; 999 = sin comunidad)",
            ),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="manzana",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(id_comunidad=999)
                    | models.Q(
                        id_comunidad__gte=1,
                        id_comunidad__lte=399,
                    )
                ),
                name="manzana_id_comunidad_valido",
            ),
        ),
    ]
