from django.db import models


class BkashLog(models.Model):
    endpoint = models.CharField(max_length=20)
    biller_ref = models.CharField(max_length=100, blank=True)
    trx_id = models.CharField(max_length=100, blank=True, db_index=True)
    request_body = models.JSONField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    http_status = models.PositiveSmallIntegerField(default=0)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.endpoint} {self.biller_ref} {self.trx_id} {self.http_status}"
