"""The core app's one table: which sections the plugin filled with demo content."""
from django.db import models


class SeededSection(models.Model):
    """A section the builder added with demo content, and hashes of that content.

    While a section's content still has ``value_hash`` nobody has edited it: the canvas
    shows "Not edited yet", and it's never borrowed as real site content for other demos.
    ``field_hashes`` (``{field name: hash}``, 2.0) tells which fields still hold their demo
    content once some were edited — those aren't borrowed either. Keyed by the section's id
    (a UUID, stable across saves).
    """

    section_id = models.CharField(max_length=64, unique=True)
    value_hash = models.CharField(max_length=40)
    field_hashes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "seeded section"

    def __str__(self):
        return self.section_id
