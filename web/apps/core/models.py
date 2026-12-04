from django.db import models


class ExchangeRate(models.Model):
    """Daily market rates against GBP (EGP per £1 and other currencies per £1)."""
    date = models.DateField(unique=True, db_index=True)
    egp = models.DecimalField(max_digits=10, decimal_places=4)
    usd = models.DecimalField(max_digits=10, decimal_places=5, null=True, blank=True)
    eur = models.DecimalField(max_digits=10, decimal_places=5, null=True, blank=True)
    aed = models.DecimalField(max_digits=10, decimal_places=5, null=True, blank=True)
    sar = models.DecimalField(max_digits=10, decimal_places=5, null=True, blank=True)
    approx = models.BooleanField(default=False, help_text="Monthly approximation of the official rate (pre-March 2024).")

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.date}: £1 = E£{self.egp}"


class NearbyCache(models.Model):
    """Cached OpenStreetMap results for "Show nearby" (one row per place, category and radius)."""
    key = models.CharField(max_length=120, unique=True)
    data = models.JSONField(default=list)
    fetched = models.DateTimeField(auto_now=True)
