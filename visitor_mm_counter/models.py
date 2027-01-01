from django.db import models


class DailyVisitor(models.Model):
    """প্রতিদিন প্রতি ভিজিটরের একটা সারি। IP বা ব্যক্তিগত তথ্য রাখা হয় না।"""
    date = models.DateField()
    visitor_id = models.CharField(max_length=64)
    page_views = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['date', 'visitor_id'], name='unique_visitor_per_day')]
