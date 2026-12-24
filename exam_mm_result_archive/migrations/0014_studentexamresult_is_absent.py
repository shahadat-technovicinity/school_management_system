from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('exam_mm_result_archive', '0013_marksentrylog_entered_by_id_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='studentexamresult',
            name='is_absent',
            field=models.BooleanField(default=False),
        ),
    ]
